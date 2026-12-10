#!/usr/bin/env python3
"""Aplica HUD/legendas aos frames do segmento e gera H.264 sem faixa de áudio."""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PIPELINE = ROOT / "pipeline"
WORK = ROOT / "work"
FONTS = PIPELINE / "fonts"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--chunk", required=True)
    args = ap.parse_args()
    import sys
    sys.path.insert(0, str(PIPELINE))
    import hud
    import roteiro

    manifest = json.loads((WORK / "manifest.json").read_text(encoding="utf-8"))
    timeline = manifest["timeline"]
    chunk = next((item for item in manifest["chunks"] if item["name"] == args.chunk), None)
    if chunk is None:
        raise SystemExit(f"Bloco desconhecido: {args.chunk}")
    width, height, fps = manifest["width"], manifest["height"], manifest["fps"]
    frame_dir = WORK / "frames" / args.chunk
    out_dir = ROOT / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_mp4 = out_dir / f"{args.chunk}.mp4"
    renderer = hud.HUD(roteiro.CENAS, roteiro.STATS, timeline, width, height,
                       fonte_dir=str(FONTS), legendas=True, toggles=roteiro.TOGGLES)
    command = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}",
        "-framerate", str(fps), "-i", "-", "-an", "-c:v", "libx264",
        "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p",
        "-r", str(fps), "-movflags", "+faststart", str(out_mp4),
    ]
    proc = subprocess.Popen(command, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    try:
        for local in range(chunk["local_start"], chunk["local_end"] + 1):
            path = frame_dir / f"{local:04d}.png"
            if not path.is_file():
                raise FileNotFoundError(path)
            image = Image.open(path).convert("RGB")
            global_frame = chunk["f0"] + local - 1
            frame = renderer.desenhar(image, global_frame)
            proc.stdin.write(frame.tobytes())
            image.close()
    except Exception:
        proc.stdin.close()
        proc.wait()
        raise
    proc.stdin.close()
    result = proc.wait()
    if result:
        raise RuntimeError(f"FFmpeg falhou ao codificar {out_mp4} (exit={result})")
    if not out_mp4.is_file() or out_mp4.stat().st_size == 0:
        raise RuntimeError(f"MP4 vazio: {out_mp4}")
    print(f"Segmento pronto: {out_mp4} ({out_mp4.stat().st_size / 1e6:.1f} MB)", flush=True)


if __name__ == "__main__":
    main()
