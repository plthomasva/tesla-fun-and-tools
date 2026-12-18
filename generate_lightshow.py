"""Tesla Light Show (.fseq v2.0 Uncompressed, 200-channel) generator.

Targets Model 3 Highland (2024+) / Model Y Juniper (2025+) with:
- Exterior lights (channels 1-30)
- Light bar nodes (channels 47-166)
- RGB interior ambient accent lighting (channels 176-193)
- Full closures choreography (mirrors, windows, liftgate/trunk, charge port)
  strictly respecting Tesla's actuation limits and timing rules.
"""

import argparse
import array
import math
import os
import struct
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import imageio_ffmpeg

# Closure command values (per xlights_keybindings.xml)
CLOSURE_IDLE = 0
CLOSURE_OPEN = 64     # 'q' = 25%
CLOSURE_DANCE = 128   # 'a' = 50%
CLOSURE_CLOSE = 191   # 'z' = 75%
CLOSURE_STOP = 255    # 'f' = 100%

# 1-based channel constants (convert to 0-based with ch - 1)
CH_L_OUTER_MAIN = 1
CH_R_OUTER_MAIN = 2
CH_L_INNER_MAIN = 3
CH_R_INNER_MAIN = 4
CH_L_SIGNATURE = 5
CH_R_SIGNATURE = 6
CH_L_CH4 = 7
CH_R_CH4 = 8
CH_L_CH5 = 9
CH_R_CH5 = 10
CH_L_CH6 = 11
CH_R_CH6 = 12
CH_L_FRONT_TURN = 13
CH_R_FRONT_TURN = 14
CH_L_FRONT_FOG = 15
CH_R_FRONT_FOG = 16
CH_L_AUX_PARK = 17
CH_R_AUX_PARK = 18
CH_L_SIDE_MARKER = 19
CH_R_SIDE_MARKER = 20
CH_L_SIDE_REPEATER = 21
CH_R_SIDE_REPEATER = 22
CH_L_REAR_TURN = 23
CH_R_REAR_TURN = 24
CH_BRAKE = 25
CH_L_TAIL = 26
CH_R_TAIL = 27
CH_REVERSE = 28
CH_REAR_FOG = 29
CH_LICENSE_PLATE = 30

# Closures (1-based)
CH_L_MIRROR = 35
CH_R_MIRROR = 36
CH_WIN_LF = 37
CH_WIN_LR = 38
CH_WIN_RF = 39
CH_WIN_RR = 40
CH_LIFTGATE = 41
CH_CHARGE_PORT = 46

# RGB Interior Ambient (1-based start of R, G, B triplets)
RGB_ZONES = [
    176,  # Center Front Display
    179,  # Right Rear
    182,  # Right Front
    185,  # Center Front
    188,  # Left Front
    191,  # Left Rear
]


def read_wav_mono_frames(wav_path: str, step_ms: int = 20):
    """Read a PCM WAV file and return per-frame RMS, bass, and high-freq energy."""
    with wave.open(wav_path, "rb") as wf:
        n_channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        framerate = wf.getframerate()
        n_frames = wf.getnframes()
        raw = wf.readframes(n_frames)

    if sampwidth != 2:
        raise ValueError(f"Expected 16-bit PCM WAV, got {sampwidth * 8}-bit")

    samples = array.array("h")
    samples.frombytes(raw)
    if n_channels > 1:
        mono = [
            sum(samples[i : i + n_channels]) / (n_channels * 32768.0)
            for i in range(0, len(samples), n_channels)
        ]
    else:
        mono = [s / 32768.0 for s in samples]

    samples_per_step = max(1, int(framerate * step_ms / 1000.0))
    total_steps = max(1, len(mono) // samples_per_step)

    rms_list = []
    bass_list = []
    treble_list = []

    # Simple 1-pole low-pass for bass (~250Hz) and diff for treble/onset
    alpha_lp = min(1.0, (2.0 * math.pi * 220.0) / framerate)
    lp = 0.0
    prev_s = 0.0

    for step in range(total_steps):
        start = step * samples_per_step
        end = min(len(mono), start + samples_per_step)
        chunk = mono[start:end]
        if not chunk:
            rms_list.append(0.0)
            bass_list.append(0.0)
            treble_list.append(0.0)
            continue

        sq_sum = 0.0
        bass_sq = 0.0
        treb_sq = 0.0
        for s in chunk:
            sq_sum += s * s
            lp += alpha_lp * (s - lp)
            bass_sq += lp * lp
            hp = s - prev_s
            treb_sq += hp * hp
            prev_s = s

        n = len(chunk)
        rms_list.append(math.sqrt(sq_sum / n))
        bass_list.append(math.sqrt(bass_sq / n))
        treble_list.append(math.sqrt(treb_sq / n))

    return normalize_features(rms_list, bass_list, treble_list)


def normalize_features(rms_list, bass_list, treble_list):
    """Normalize energy curves to [0, 1] and detect beat/onset frames."""
    def norm(arr):
        p95 = sorted(arr)[max(0, int(len(arr) * 0.96) - 1)] if arr else 1.0
        scale = p95 if p95 > 1e-6 else 1.0
        return [min(1.0, v / scale) for v in arr]

    rms_n = norm(rms_list)
    bass_n = norm(bass_list)
    treb_n = norm(treble_list)

    # Onset detection via local moving average flux
    onsets = [False] * len(rms_n)
    win = 12  # ~240ms
    cooldown = 0
    for i in range(win, len(rms_n)):
        if cooldown > 0:
            cooldown -= 1
            continue
        local_avg = sum(bass_n[i - win : i]) / win
        if bass_n[i] > local_avg * 1.32 + 0.08 and bass_n[i] > 0.25:
            onsets[i] = True
            cooldown = 8  # >= 160ms between beats (~max 375 BPM)

    return rms_n, bass_n, treb_n, onsets


def set_ch(frame: bytearray, ch_1based: int, val: int):
    frame[ch_1based - 1] = max(0, min(255, int(val)))


def set_rgb(frame: bytearray, start_ch_1based: int, r: int, g: int, b: int):
    frame[start_ch_1based - 1] = max(0, min(255, int(r)))
    frame[start_ch_1based] = max(0, min(255, int(g)))
    frame[start_ch_1based + 1] = max(0, min(255, int(b)))


def decode_to_pcm_wav(audio_path: str, out_wav: str):
    """Decode any audio format to 16-bit PCM mono 44.1kHz WAV via imageio-ffmpeg."""
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    subprocess.run(
        [ffmpeg, "-y", "-i", audio_path, "-ac", "1", "-ar", "44100", "-c:a", "pcm_s16le", out_wav],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def generate_fseq(audio_path: str, out_fseq: str, step_ms: int = 20):
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp_wav = tmp.name
    try:
        decode_to_pcm_wav(audio_path, tmp_wav)
        rms_n, bass_n, treb_n, onsets = read_wav_mono_frames(tmp_wav, step_ms=step_ms)
    finally:
        if os.path.exists(tmp_wav):
            os.remove(tmp_wav)
    n_frames = len(rms_n)
    n_channels = 200
    duration_s = n_frames * step_ms / 1000.0

    frames = [bytearray(n_channels) for _ in range(n_frames)]

    # Track beat index for alternating left/right rock choreography
    beat_idx = 0
    beat_flash = 0.0
    snare_flash = 0.0

    for i in range(n_frames):
        t = i * step_ms / 1000.0
        rms = rms_n[i]
        bass = bass_n[i]
        treb = treb_n[i]
        f = frames[i]

        if onsets[i]:
            beat_idx += 1
            beat_flash = 1.0
        else:
            beat_flash *= 0.80

        if treb > 0.55 and rms > 0.35:
            snare_flash = 1.0
        else:
            snare_flash *= 0.78

        is_high_energy = rms > 0.55

        # 1. Signature DRLs & Tail lights: pulse with overall energy
        sig_val = 255 if rms > 0.15 else 0
        set_ch(f, CH_L_SIGNATURE, sig_val)
        set_ch(f, CH_R_SIGNATURE, sig_val)
        set_ch(f, CH_L_TAIL, 255 if rms > 0.12 else 0)
        set_ch(f, CH_R_TAIL, 255 if rms > 0.12 else 0)

        # 2. Outer & Inner Main Beams: alternate left/right on beats, both on drops!
        if beat_flash > 0.45:
            if is_high_energy:
                set_ch(f, CH_L_OUTER_MAIN, 255)
                set_ch(f, CH_R_OUTER_MAIN, 255)
            elif beat_idx % 2 == 0:
                set_ch(f, CH_L_OUTER_MAIN, 255)
            else:
                set_ch(f, CH_R_OUTER_MAIN, 255)

        if snare_flash > 0.45:
            set_ch(f, CH_L_INNER_MAIN, 255)
            set_ch(f, CH_R_INNER_MAIN, 255)

        # 3. Ramping channels 4-6: smooth breathing wave
        ramp_val = int(128 + 127 * math.sin(t * 2.5))
        for ch in (CH_L_CH4, CH_R_CH4, CH_L_CH5, CH_R_CH5, CH_L_CH6, CH_R_CH6):
            set_ch(f, ch, ramp_val if rms > 0.25 else 0)

        # 4. Turn signals & Side Repeaters: crisp alternating rock accents
        if beat_flash > 0.55:
            if beat_idx % 2 == 0:
                set_ch(f, CH_L_FRONT_TURN, 255)
                set_ch(f, CH_L_REAR_TURN, 255)
                set_ch(f, CH_L_SIDE_REPEATER, 255)
            else:
                set_ch(f, CH_R_FRONT_TURN, 255)
                set_ch(f, CH_R_REAR_TURN, 255)
                set_ch(f, CH_R_SIDE_REPEATER, 255)

        # 5. Front Fogs, Brake, Reverse, License Plate
        if bass > 0.5:
            set_ch(f, CH_L_FRONT_FOG, 255)
            set_ch(f, CH_R_FRONT_FOG, 255)
        if snare_flash > 0.55:
            set_ch(f, CH_BRAKE, 255)
        if is_high_energy and beat_flash > 0.7:
            set_ch(f, CH_REVERSE, 255)
            set_ch(f, CH_REAR_FOG, 255)
        if rms > 0.2:
            set_ch(f, CH_LICENSE_PLATE, 255)
        if beat_flash > 0.35:
            set_ch(f, CH_L_AUX_PARK, 255)
            set_ch(f, CH_R_AUX_PARK, 255)

        # 6. Light Bars (ch 47-166): Knight-Rider / sweeping rock scanner
        sweep_pos = (math.sin(t * 4.0) + 1.0) * 0.5  # 0..1
        for bar_start in (47, 77, 107, 137):
            for idx in range(30):
                dist = abs((idx / 29.0) - sweep_pos)
                if dist < 0.16 or (is_high_energy and beat_flash > 0.65):
                    brightness = int(255 * max(0.3, rms))
                    set_ch(f, bar_start + idx, brightness)

        # 7. Model 3 Highland / Y Juniper RGB Interior Ambient (ch 176-193)
        # Bon Jovi rock palette: fiery red -> amber gold -> electric cyan on peaks
        if is_high_energy and beat_flash > 0.65:
            r, g, b = 255, 255, 255  # white flash on big chorus hits
        elif is_high_energy:
            r, g, b = 255, int(40 + 120 * treb), 0  # fiery red/orange
        else:
            r = int(180 * rms + 40)
            g = int(40 * treb)
            b = int(220 * (1.0 - bass) * 0.6 + 35)  # deep rock blue/magenta
        for z_idx, z_start in enumerate(RGB_ZONES):
            phase = (z_idx + beat_idx) % 3
            if phase == 0 or is_high_energy:
                set_rgb(f, z_start, r, g, b)
            else:
                set_rgb(f, z_start, r // 2, g // 2, b // 2)

        # 8. Closures Choreography (respecting Tesla limits & durations!)
        # Windows (limit 6): Open at 1.0s, Dance 65s-80s, Close near end
        if 1.0 <= t < 1.5:
            for w in (CH_WIN_LF, CH_WIN_LR, CH_WIN_RF, CH_WIN_RR):
                set_ch(f, w, CLOSURE_OPEN)
        elif duration_s > 90 and 65.0 <= t < 80.0:
            for w in (CH_WIN_LF, CH_WIN_LR, CH_WIN_RF, CH_WIN_RR):
                set_ch(f, w, CLOSURE_DANCE)
        elif duration_s > 15 and (duration_s - 6.0) <= t < (duration_s - 5.5):
            for w in (CH_WIN_LF, CH_WIN_LR, CH_WIN_RF, CH_WIN_RR):
                set_ch(f, w, CLOSURE_CLOSE)

        # Liftgate/Trunk (limit 6): Open at 2s (takes ~14s), Dance 55s-75s, Close at end
        if duration_s > 30:
            if 2.0 <= t < 2.5:
                set_ch(f, CH_LIFTGATE, CLOSURE_OPEN)
            elif duration_s > 85 and 55.0 <= t < 75.0:
                set_ch(f, CH_LIFTGATE, CLOSURE_DANCE)
            elif (duration_s - 6.0) <= t < (duration_s - 5.5):
                set_ch(f, CH_LIFTGATE, CLOSURE_CLOSE)

        # Charge Port (limit 3): Open at 3s, Rainbow Dance 10s-40s, Close at 45s
        if duration_s > 50:
            if 3.0 <= t < 3.5:
                set_ch(f, CH_CHARGE_PORT, CLOSURE_OPEN)
            elif 10.0 <= t < 40.0:
                set_ch(f, CH_CHARGE_PORT, CLOSURE_DANCE)
            elif 45.0 <= t < 45.5:
                set_ch(f, CH_CHARGE_PORT, CLOSURE_CLOSE)

        # Mirrors (limit 20, no Dance): Fold/Unfold on major 25s intervals
        for m_t in (20.0, 50.0, 80.0, 110.0, 140.0, 170.0):
            if duration_s > m_t + 10.0:
                if m_t <= t < m_t + 0.5:
                    set_ch(f, CH_L_MIRROR, CLOSURE_CLOSE)
                    set_ch(f, CH_R_MIRROR, CLOSURE_CLOSE)
                elif (m_t + 3.0) <= t < (m_t + 3.5):
                    set_ch(f, CH_L_MIRROR, CLOSURE_OPEN)
                    set_ch(f, CH_R_MIRROR, CLOSURE_OPEN)

    # Write FSEQ v2.0 Uncompressed header (32 bytes)
    data_offset = 32
    header = struct.pack(
        "<4sHBBHIIBBBBHBBH",
        b"PSEQ",
        data_offset,
        0,  # minor = 0 -> v2.0
        2,  # major = 2
        32,  # variable data header offset
        n_channels,
        n_frames,
        step_ms,
        0,  # flags
        0,  # compression_type = 0 (uncompressed)
        0,  # num_compression_blocks
        0,  # num_sparse_ranges
        0,  # flags2
        0,  # reserved
        0,  # uuid_lo
    )
    assert len(header) == 28
    header = header + b"\x00\x00\x00\x00"  # pad to 32 bytes

    with open(out_fseq, "wb") as out:
        out.write(header)
        for frame in frames:
            out.write(frame)

    print(f"Wrote {out_fseq}: {n_frames} frames, {step_ms}ms step, {duration_s:.2f}s, {n_channels} channels")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("wav_path", help="Input 16-bit PCM WAV file")
    parser.add_argument("out_fseq", help="Output lightshow.fseq path")
    parser.add_argument("--step-ms", type=int, default=20)
    args = parser.parse_args()
    generate_fseq(args.wav_path, args.out_fseq, step_ms=args.step_ms)
