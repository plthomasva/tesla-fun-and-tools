# Tesla Fun and Tools

Personal utilities for creating Tesla Light Shows (Model 3 Highland / Model Y Juniper), synthesizing custom `LockChime.wav` & `Boombox` sounds, and triaging/decrypting TeslaCam footage.

Licensed under **CC BY-NC 4.0** (see [LICENSE](LICENSE)). Third-party tools are referenced rather than duplicated.

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Tools

### 1. Light Show Generator (`generate_lightshow.py`)
Generates a 200-channel FSEQ v2.0 Uncompressed (`20 ms` step) `lightshow.fseq` from any audio file (`.mp3`, `.wav`, `.m4a`, etc.) using beat/onset and frequency-band analysis, targeting Model 3 Highland / Model Y Juniper (exterior lights, light bars, RGB interior ambient lighting, and closures).

```powershell
python generate_lightshow.py path\to\song.mp3 LightShow\lightshow.fseq
```

To validate against Tesla's official spec, clone [teslamotors/light-show](https://github.com/teslamotors/light-show) into `vendor\light-show`:
```powershell
git clone --depth 1 https://github.com/teslamotors/light-show.git vendor\light-show
python vendor\light-show\validator.py LightShow\lightshow.fseq
```

### 2. Browser Light Show Previewer (`build_preview.py`)
Builds a self-contained HTML5 Canvas + Audio visualizer (`preview.html`) that embeds `lightshow.fseq` and plays `lightshow.wav` in sync.

```powershell
python build_preview.py --fseq LightShow\lightshow.fseq --audio lightshow.wav --out LightShow\preview.html
```

### 3. Custom Lock Chime & Boombox Synthesizer (`generate_blubury_sounds.py`)
Synthesizes `LockChime.wav` (under 1 MB) and 5 playful `Boombox\*.wav` sounds.

```powershell
python generate_blubury_sounds.py --out-dir .\output
```

### 4. TeslaCam Metadata Triage (`analyze_teslacam.py`)
Scans unencrypted `SentryClips` and `SavedClips` `event.json` files and summarizes triggers by `reason`, `camera`, and `city`.

```powershell
python analyze_teslacam.py D:\TeslaCam
```

### 5. Overnight EncryptedClips Batch Decryption (`decrypt_teslacam_overnight.ps1`)
Automates batch decryption of Tesla 2026.20+ `EncryptedClips` using [XGxF3/tesla-dashcam-decrypt](https://github.com/XGxF3/tesla-dashcam-decrypt) (MIT License, cloned into `vendor\tesla-dashcam-decrypt` on first run), verifies each decrypted `.mp4` with `ffmpeg`, and deletes the original encrypted `.mp4` only after verification passes.

```powershell
.\decrypt_teslacam_overnight.ps1 -Token "YOUR_TESLA_BEARER_TOKEN" -ArchiveRoot "G:\My Drive\TeslaCam Archive\2026-12-17"
```

## Third-Party References & Licenses
- **[teslamotors/light-show](https://github.com/teslamotors/light-show)** — Official Tesla Light Show specification & `validator.py`.
- **[XGxF3/tesla-dashcam-decrypt](https://github.com/XGxF3/tesla-dashcam-decrypt)** — MIT License. Batch decryption for Tesla 2026.20+ `EncryptedClips`.
- **[imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg)** — BSD 2-Clause License. Bundled `ffmpeg` binary for audio decoding and MP4 verification.
