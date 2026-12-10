#!/usr/bin/env python3
"""Renderiza um intervalo local de uma cena em Blender e compõe o segmento sem áudio."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PIPELINE = ROOT / "pipeline"
WORK = ROOT / "work"
BLENDER = Path(os.environ.get("BLENDER_BIN", ROOT / "blender" / "blender"))
WIDTH, HEIGHT, SAMPLES, FPS = 1080, 1920, 48, 25


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--chunk", required=True, help="nome estável do segmento no manifest")
    args = ap.parse_args()
    manifest = json.loads((WORK / "manifest.json").read_text(encoding="utf-8"))
    chunk = next((item for item in manifest["chunks"] if item["name"] == args.chunk), None)
    if chunk is None:
        raise SystemExit(f"Bloco desconhecido: {args.chunk}")
    frame_dir = WORK / "frames" / args.chunk
    frame_dir.mkdir(parents=True, exist_ok=True)
    blender_script = PIPELINE / "cena3d.py"
    command = [
        str(BLENDER), "-b", "-t", "2", "--factory-startup", "-noaudio", "-P", str(blender_script), "--",
        "--cena", str(chunk["id"]), "--n", str(chunk["n"]),
        "--ini", str(chunk["local_start"]), "--fim", str(chunk["local_end"]),
        "--out", str(frame_dir), "--w", str(WIDTH), "--h", str(HEIGHT),
        "--amostras", str(SAMPLES), "--fps", str(FPS), "--cpu",
    ]
    print("Blender:", " ".join(command), flush=True)
    proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    tail: list[str] = []
    assert proc.stdout is not None
    for line in proc.stdout:
        print(line, end="", flush=True)
        tail.append(line)
        tail = tail[-100:]
    code = proc.wait()
    expected = list(range(chunk["local_start"], chunk["local_end"] + 1))
    missing = [n for n in expected if not (frame_dir / f"{n:04d}.png").is_file()]
    if code != 0 or missing or "CENA_OK" not in "".join(tail):
        raise RuntimeError(f"Render falhou (exit={code}, frames ausentes={missing[:10]}):\n{''.join(tail)}")
    print(f"Render concluído: {len(expected)} frames; aplicando HUD e codificando MP4.", flush=True)
    result = subprocess.run([
        sys.executable, str(PIPELINE / "compose_chunk.py"), "--chunk", args.chunk,
    ], check=False)
    if result.returncode:
        raise RuntimeError(f"Composição do bloco falhou: {result.returncode}")


if __name__ == "__main__":
    main()
