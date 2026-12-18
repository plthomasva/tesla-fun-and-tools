"""Build a self-contained HTML5 Canvas + Audio visualizer for lightshow.fseq + lightshow.wav."""
import argparse
import base64
from pathlib import Path


def build_preview(fseq_path: Path, audio_name: str, out_html: Path, title: str):
    fseq_bytes = fseq_path.read_bytes()
    fseq_b64 = base64.b64encode(fseq_bytes).decode("ascii")
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Tesla Light Show Preview - It's My Life (Bon Jovi)</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; padding: 20px;
    background: #0b0e14; color: #e6edf3;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    display: flex; flex-direction: column; align-items: center;
  }}
  h1 {{ margin: 0 0 6px; font-size: 20px; font-weight: 600; }}
  .sub {{ color: #8b949e; font-size: 13px; margin-bottom: 14px; }}
  .controls {{
    display: flex; align-items: center; gap: 14px;
    background: #161b22; border: 1px solid #30363d; border-radius: 10px;
    padding: 10px 16px; margin-bottom: 16px; width: 760px; max-width: 96vw;
  }}
  audio {{ flex: 1; height: 36px; }}
  .time {{ font-variant-numeric: tabular-nums; font-size: 13px; color: #79c0ff; min-width: 110px; text-align: right; }}
  canvas {{
    background: radial-gradient(circle at 50% 50%, #151b26 0%, #090c10 75%);
    border: 1px solid #30363d; border-radius: 14px;
    width: 760px; max-width: 96vw; height: auto;
  }}
  .closures {{
    display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px;
    margin-top: 14px; width: 760px; max-width: 96vw;
  }}
  .card {{
    background: #161b22; border: 1px solid #30363d; border-radius: 8px;
    padding: 10px 12px; font-size: 12px;
  }}
  .card .label {{ color: #8b949e; margin-bottom: 4px; }}
  .card .val {{ font-weight: 600; font-size: 14px; color: #58a6ff; }}
</style>
</head>
<body>
  <h1>Tesla Light Show Preview — {title}</h1>
  <div class="sub">Model 3 Highland / Model Y Juniper (200 channels, 20 ms step, 44.1 kHz WAV)</div>
  <div class="controls">
    <audio id="audio" src="{audio_name}" controls></audio>
    <div class="time" id="timeLabel">0:00.0 / 3:44.5</div>
  </div>
  <canvas id="stage" width="760" height="480"></canvas>
  <div class="closures">
    <div class="card"><div class="label">Mirrors</div><div class="val" id="cMirrors">Idle</div></div>
    <div class="card"><div class="label">Windows</div><div class="val" id="cWindows">Idle</div></div>
    <div class="card"><div class="label">Liftgate / Trunk</div><div class="val" id="cTrunk">Idle</div></div>
    <div class="card"><div class="label">Charge Port</div><div class="val" id="cPort">Idle</div></div>
  </div>

<script>
const FSEQ_B64 = "{fseq_b64}";
const bin = atob(FSEQ_B64);
const bytes = new Uint8Array(bin.length);
for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
const dv = new DataView(bytes.buffer);
const dataOffset = dv.getUint16(4, true);
const nChannels = dv.getUint32(10, true);
const nFrames = dv.getUint32(14, true);
const stepMs = dv.getUint8(18);

const audio = document.getElementById("audio");
const canvas = document.getElementById("stage");
const ctx = canvas.getContext("2d");
const timeLabel = document.getElementById("timeLabel");

const cMirrors = document.getElementById("cMirrors");
const cWindows = document.getElementById("cWindows");
const cTrunk = document.getElementById("cTrunk");
const cPort = document.getElementById("cPort");

let mirrorState = "Open", windowState = "Closed", trunkState = "Closed", portState = "Closed";

function ch(frameIdx, ch1) {{
  if (frameIdx < 0 || frameIdx >= nFrames) return 0;
  return bytes[dataOffset + frameIdx * nChannels + (ch1 - 1)];
}}

function closureLabel(val, current) {{
  if (val >= 250) return "Stop";
  if (val >= 180) return "Closing / Closed";
  if (val >= 120) return "Dancing";
  if (val >= 55) return "Opening / Open";
  return current;
}}

function glowCircle(x, y, r, alpha, color) {{
  if (alpha <= 0.02) return;
  ctx.save();
  ctx.globalAlpha = Math.min(1, alpha);
  ctx.shadowBlur = r * 2.5;
  ctx.shadowColor = color;
  ctx.fillStyle = color;
  ctx.beginPath();
  ctx.arc(x, y, r, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();
}}

function draw(frameIdx) {{
  ctx.clearRect(0, 0, canvas.width, canvas.height);

  // Top-down Tesla silhouette (center x=380, y=240; front = top)
  ctx.save();
  ctx.strokeStyle = "#30363d";
  ctx.fillStyle = "#161b22";
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.roundRect(275, 75, 210, 330, 52);
  ctx.fill();
  ctx.stroke();

  // Windshield & roof glass
  ctx.fillStyle = "#0d1117";
  ctx.beginPath();
  ctx.roundRect(298, 130, 164, 210, 26);
  ctx.fill();
  ctx.restore();

  // RGB Interior Ambient Zones (176..193)
  const zones = [
    {{ ch: 176, x: 380, y: 155, w: 60, h: 10 }}, // Center Front Display
    {{ ch: 185, x: 380, y: 175, w: 120, h: 8 }}, // Center Front
    {{ ch: 188, x: 312, y: 215, w: 10, h: 55 }}, // Left Front
    {{ ch: 182, x: 448, y: 215, w: 10, h: 55 }}, // Right Front
    {{ ch: 191, x: 312, y: 285, w: 10, h: 50 }}, // Left Rear
    {{ ch: 179, x: 448, y: 285, w: 10, h: 50 }}, // Right Rear
  ];
  for (const z of zones) {{
    const r = ch(frameIdx, z.ch), g = ch(frameIdx, z.ch + 1), b = ch(frameIdx, z.ch + 2);
    if (r + g + b > 10) {{
      ctx.save();
      const col = `rgb(${{r}},${{g}},${{b}})`;
      ctx.shadowBlur = 18;
      ctx.shadowColor = col;
      ctx.fillStyle = col;
      ctx.fillRect(z.x - z.w/2, z.y - z.h/2, z.w, z.h);
      ctx.restore();
    }}
  }}

  // Front Light Bar (47-106) & Rear Light Bar (107-166)
  for (let i = 0; i < 30; i++) {{
    const lf = ch(frameIdx, 47 + i) / 255;
    const rf = ch(frameIdx, 77 + i) / 255;
    glowCircle(380 - (29 - i) * 3.1, 78, 2.5, lf, "#e6f4ff");
    glowCircle(380 + i * 3.1, 78, 2.5, rf, "#e6f4ff");

    const lr = ch(frameIdx, 107 + i) / 255;
    const rr = ch(frameIdx, 137 + i) / 255;
    glowCircle(380 - (29 - i) * 3.1, 402, 2.5, lr, "#ff3b30");
    glowCircle(380 + i * 3.1, 402, 2.5, rr, "#ff3b30");
  }}

  // Exterior Headlights / Turns / Fogs / Tails / Brake / Reverse
  glowCircle(305, 86, 12, ch(frameIdx, 1) / 255, "#ffffff"); // L Outer Main
  glowCircle(455, 86, 12, ch(frameIdx, 2) / 255, "#ffffff"); // R Outer Main
  glowCircle(328, 84, 10, ch(frameIdx, 3) / 255, "#dceeff"); // L Inner Main
  glowCircle(432, 84, 10, ch(frameIdx, 4) / 255, "#dceeff"); // R Inner Main
  glowCircle(315, 92, 8, ch(frameIdx, 5) / 255, "#99d6ff");  // L Signature
  glowCircle(445, 92, 8, ch(frameIdx, 6) / 255, "#99d6ff");  // R Signature
  glowCircle(292, 98, 9, ch(frameIdx, 13) / 255, "#ff9f0a"); // L Front Turn
  glowCircle(468, 98, 9, ch(frameIdx, 14) / 255, "#ff9f0a"); // R Front Turn
  glowCircle(315, 76, 8, ch(frameIdx, 15) / 255, "#ffffff"); // L Fog
  glowCircle(445, 76, 8, ch(frameIdx, 16) / 255, "#ffffff"); // R Fog
  glowCircle(276, 165, 6, ch(frameIdx, 21) / 255, "#ff9f0a");// L Repeater
  glowCircle(484, 165, 6, ch(frameIdx, 22) / 255, "#ff9f0a");// R Repeater

  glowCircle(305, 396, 11, ch(frameIdx, 26) / 255, "#ff3b30"); // L Tail
  glowCircle(455, 396, 11, ch(frameIdx, 27) / 255, "#ff3b30"); // R Tail
  glowCircle(292, 386, 9, ch(frameIdx, 23) / 255, "#ff9f0a");  // L Rear Turn
  glowCircle(468, 386, 9, ch(frameIdx, 24) / 255, "#ff9f0a");  // R Rear Turn
  glowCircle(380, 398, 12, ch(frameIdx, 25) / 255, "#ff1e1e"); // Brake
  glowCircle(355, 404, 7, ch(frameIdx, 28) / 255, "#ffffff");  // Reverse
  glowCircle(405, 404, 7, ch(frameIdx, 28) / 255, "#ffffff");  // Reverse

  // Labels
  ctx.fillStyle = "#8b949e";
  ctx.font = "12px sans-serif";
  ctx.textAlign = "center";
  ctx.fillText("FRONT", 380, 48);
  ctx.fillText("REAR", 380, 444);

  // Closures
  mirrorState = closureLabel(ch(frameIdx, 35), mirrorState);
  windowState = closureLabel(ch(frameIdx, 37), windowState);
  trunkState = closureLabel(ch(frameIdx, 41), trunkState);
  portState = closureLabel(ch(frameIdx, 46), portState);
  cMirrors.textContent = mirrorState;
  cWindows.textContent = windowState;
  cTrunk.textContent = trunkState;
  cPort.textContent = portState;
}}

function fmt(sec) {{
  const m = Math.floor(sec / 60);
  const s = (sec % 60).toFixed(1).padStart(4, "0");
  return `${{m}}:${{s}}`;
}}

function tick() {{
  const t = audio.currentTime || 0;
  const frameIdx = Math.min(nFrames - 1, Math.floor((t * 1000) / stepMs));
  draw(frameIdx);
  timeLabel.textContent = `${{fmt(t)}} / ${{fmt(nFrames * stepMs / 1000)}}`;
  requestAnimationFrame(tick);
}}
tick();
</script>
</body>
</html>
"""
    out_html.write_text(html, encoding="utf-8")
    print(f"Wrote {out_html} ({out_html.stat().st_size} bytes)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fseq", default="lightshow.fseq", help="Path to lightshow.fseq")
    parser.add_argument("--audio", default="lightshow.wav", help="Audio filename/path relative to preview.html")
    parser.add_argument("--out", default="preview.html", help="Output HTML path")
    parser.add_argument("--title", default="Custom Light Show", help="Display title")
    args = parser.parse_args()
    build_preview(Path(args.fseq), args.audio, Path(args.out), args.title)
