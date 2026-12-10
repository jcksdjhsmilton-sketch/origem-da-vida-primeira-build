#!/usr/bin/env python3
"""Renderiza um frame em qualidade máxima antes de lançar todos os blocos."""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work"
BLENDER = Path(os.environ.get("BLENDER_BIN", ROOT / "blender" / "blender"))


def main() -> None:
    manifest = json.loads((WORK / "manifest.json").read_text(encoding="utf-8"))
    chunk = manifest["chunks"][0]
    frame_dir = WORK / "smoke"
    frame_dir.mkdir(parents=True, exist_ok=True)
    command = [
        str(BLENDER), "-b", "-t", "2", "--factory-startup", "-noaudio", "-P",
        str(ROOT / "pipeline" / "cena3d.py"), "--",
        "--cena", str(chunk["id"]), "--n", str(chunk["n"]),
        "--frames", str(chunk["local_start"]), "--out", str(frame_dir),
        "--w", str(manifest["width"]), "--h", str(manifest["height"]),
        "--amostras", str(manifest["samples"]), "--fps", str(manifest["fps"]), "--cpu",
    ]
    print("Teste Blender CPU/OIDN em qualidade máxima:", " ".join(command), flush=True)
    subprocess.run(command, check=True)
    image_path = frame_dir / f"{chunk['local_start']:04d}.png"
    if not image_path.is_file():
        raise FileNotFoundError(f"Blender não produziu o frame de teste: {image_path}")
    with Image.open(image_path) as image:
        if image.size != (manifest["width"], manifest["height"]):
            raise RuntimeError(f"Resolução de teste inesperada: {image.size}")
    print(f"Smoke test aprovado: {image_path.name}, {manifest['width']}x{manifest['height']}.", flush=True)


if __name__ == "__main__":
    main()
