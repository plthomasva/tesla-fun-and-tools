"""Synthesize cute Blu~bury Tesla LockChime.wav and 5 Boombox/*.wav files."""
import array
import math
import os
import wave
from pathlib import Path

SR = 44100


def write_wav(path: Path, samples: list[float]):
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = array.array("h", [max(-32767, min(32767, int(s * 32767))) for s in samples])
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    print(f"Wrote {path} ({path.stat().st_size} bytes, {len(samples)/SR:.2f}s)")


def tone(freq_fn, dur: float, amp: float = 0.5, attack: float = 0.01, decay: float = 4.0, harmonics=(1.0, 0.25)):
    n = int(SR * dur)
    out = []
    phase = 0.0
    for i in range(n):
        t = i / SR
        f = freq_fn(t) if callable(freq_fn) else freq_fn
        phase += 2.0 * math.pi * f / SR
        env = min(1.0, t / max(1e-4, attack)) * math.exp(-decay * t)
        val = 0.0
        for h_idx, h_amp in enumerate(harmonics, start=1):
            val += h_amp * math.sin(phase * h_idx)
        out.append(amp * env * val)
    return out


def mix_at(buf: list[float], part: list[float], start_s: float):
    idx0 = int(start_s * SR)
    for i, v in enumerate(part):
        if 0 <= idx0 + i < len(buf):
            buf[idx0 + i] = max(-0.95, min(0.95, buf[idx0 + i] + v))


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", default="./output", help="Output directory for LockChime.wav and Boombox/")
    args = parser.parse_args()
    base = Path(args.out_dir)

    # 1. LockChime.wav: bubbly marimba bloop-ding (C6 -> G6)
    lock_buf = [0.0] * int(SR * 0.85)
    mix_at(lock_buf, tone(lambda t: 620 + 420 * min(1.0, t / 0.06), 0.25, 0.55, 0.005, 10.0, (1.0, 0.15)), 0.02)
    mix_at(lock_buf, tone(1567.98, 0.55, 0.50, 0.005, 6.5, (1.0, 0.2, 0.08)), 0.16)
    write_wav(base / "LockChime.wav", lock_buf)

    # 2. Boombox 1: Friendly Bicycle Bell (double ring-ring!)
    bell_buf = [0.0] * int(SR * 1.25)
    for start in (0.02, 0.36):
        mix_at(bell_buf, tone(2093.0, 0.32, 0.40, 0.003, 9.0, (1.0, 0.3, 0.15)), start)
        mix_at(bell_buf, tone(2637.0, 0.32, 0.30, 0.003, 10.0, (1.0, 0.2)), start + 0.02)
    write_wav(base / "Boombox" / "Blu-bury_Bicycle_Bell.wav", bell_buf)

    # 3. Boombox 2: Retro Coin Bling (B5 -> E6)
    coin_buf = [0.0] * int(SR * 0.75)
    mix_at(coin_buf, tone(987.77, 0.12, 0.45, 0.004, 12.0, (1.0, 0.2)), 0.02)
    mix_at(coin_buf, tone(1318.51, 0.55, 0.50, 0.004, 5.5, (1.0, 0.25)), 0.10)
    write_wav(base / "Boombox" / "Blu-bury_Coin_Bling.wav", coin_buf)

    # 4. Boombox 3: Happy Droid Chirp (3 cute rising chirps)
    chirp_buf = [0.0] * int(SR * 0.95)
    mix_at(chirp_buf, tone(lambda t: 900 + 600 * (t / 0.14), 0.14, 0.45, 0.008, 6.0, (1.0, 0.1)), 0.02)
    mix_at(chirp_buf, tone(lambda t: 1300 - 250 * (t / 0.12), 0.12, 0.40, 0.008, 7.0, (1.0, 0.1)), 0.20)
    mix_at(chirp_buf, tone(lambda t: 1100 + 950 * (t / 0.22), 0.24, 0.48, 0.008, 5.0, (1.0, 0.15)), 0.36)
    write_wav(base / "Boombox" / "Blu-bury_Happy_Chirp.wav", chirp_buf)

    # 5. Boombox 4: Playful Boing + Pop
    boing_buf = [0.0] * int(SR * 0.85)
    mix_at(boing_buf, tone(lambda t: 220 + 280 * math.sin(t * 22) + 260 * t, 0.55, 0.55, 0.005, 4.5, (1.0, 0.3)), 0.02)
    mix_at(boing_buf, tone(lambda t: 500 + 900 * (t / 0.08), 0.09, 0.45, 0.003, 18.0, (1.0,)), 0.60)
    write_wav(base / "Boombox" / "Blu-bury_Boing_Pop.wav", boing_buf)

    # 6. Boombox 5: Ta-Da Fanfare (C5-E5-G5-C6)
    tada_buf = [0.0] * int(SR * 1.5)
    mix_at(tada_buf, tone(523.25, 0.18, 0.35, 0.008, 8.0, (1.0, 0.35, 0.15)), 0.02)
    for freq in (523.25, 659.25, 783.99, 1046.50):
        mix_at(tada_buf, tone(freq, 1.1, 0.22, 0.015, 2.8, (1.0, 0.35, 0.15)), 0.22)
    write_wav(base / "Boombox" / "Blu-bury_Tada_Fanfare.wav", tada_buf)


if __name__ == "__main__":
    main()
