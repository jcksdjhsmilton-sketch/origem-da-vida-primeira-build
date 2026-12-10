#!/usr/bin/env python3
"""Concatena todos os segmentos, adiciona a narração e valida o vídeo final."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work"
SEGMENTS = ROOT / "segments"
OUTPUT = ROOT / "como_era_antes_da_primeira_build.mp4"


def run(command: list[str]) -> str:
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    return result.stdout.strip()


def main() -> None:
    manifest = json.loads((WORK / "manifest.json").read_text(encoding="utf-8"))
    chunks = manifest["chunks"]
    missing = [chunk["name"] for chunk in chunks if not (SEGMENTS / f"{chunk['name']}.mp4").is_file()]
    if missing:
        raise FileNotFoundError(f"Faltam {len(missing)} segmentos, por exemplo: {missing[:5]}")
    audio = WORK / "narracao.wav"
    if not audio.is_file() or audio.stat().st_size == 0:
        raise FileNotFoundError(f"Áudio preparado ausente/vazio: {audio}")

    concat_list = ROOT / "segments.txt"
    ordered = sorted(chunks, key=lambda item: item["global_start"])
    # Nomes são gerados pelo próprio pipeline, sem espaços ou aspas.
    concat_list.write_text("".join(f"file '{(SEGMENTS / (c['name'] + '.mp4')).resolve()}'\n" for c in ordered), encoding="utf-8")
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", str(concat_list), "-i", str(audio),
        "-map", "0:v:0", "-map", "1:a:0", "-c:v", "libx264", "-preset", "medium",
        "-crf", "17", "-pix_fmt", "yuv420p", "-r", str(manifest["fps"]),
        "-af", "loudnorm=I=-14:TP=-1.5:LRA=11,apad", "-c:a", "aac", "-b:a", "192k",
        "-shortest", "-movflags", "+faststart", str(OUTPUT),
    ], check=True)

    info = json.loads(run([
        "ffprobe", "-v", "error", "-show_entries", "format=duration,size:stream=codec_type,width,height,avg_frame_rate",
        "-of", "json", str(OUTPUT),
    ]))
    video = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), None)
    audio_stream = any(s.get("codec_type") == "audio" for s in info.get("streams", []))
    if not video or (video.get("width"), video.get("height")) != (manifest["width"], manifest["height"]):
        raise RuntimeError(f"Dimensões inesperadas no vídeo final: {video}")
    if video.get("avg_frame_rate") != f"{manifest['fps']}/1":
        raise RuntimeError(f"FPS inesperado no vídeo final: {video.get('avg_frame_rate')}")
    if not audio_stream:
        raise RuntimeError("A faixa de áudio não foi incluída no MP4 final")
    print(f"Vídeo validado: {OUTPUT.name} | {info['format']['duration']}s | "
          f"{video['width']}x{video['height']} @ {video['avg_frame_rate']} | "
          f"{float(info['format']['size']) / 1e6:.1f} MB", flush=True)


if __name__ == "__main__":
    main()
