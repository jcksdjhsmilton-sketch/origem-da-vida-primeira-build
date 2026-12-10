#!/usr/bin/env python3
"""Prepara o áudio/timeline e descreve blocos independentes para GitHub Actions."""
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
AUDIO_SOURCE = ROOT / "audio" / "narracao.mp3"
FPS = 25
WIDTH, HEIGHT, SAMPLES = 1080, 1920, 48
CHUNK_FRAMES = 30
sys.path.insert(0, str(PIPELINE))
import roteiro  # noqa: E402
import sincronia  # noqa: E402


def run(command: list[str]) -> str:
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    return result.stdout.strip()


def transcribe_words(audio_path: Path) -> list[tuple[str, float, float]] | None:
    try:
        from faster_whisper import WhisperModel

        model = WhisperModel("small", device="cpu", compute_type="int8")
        segments, _ = model.transcribe(str(audio_path), language="pt", word_timestamps=True)
        words = [(w.word.strip(), float(w.start), float(w.end)) for segment in segments for w in segment.words]
        if not words:
            raise RuntimeError("Whisper não retornou palavras")
        print(f"Whisper alinhou {len(words)} palavras", flush=True)
        return words
    except Exception as exc:
        print(f"Aviso: Whisper indisponível ({exc}); usando sincronização proporcional ao texto.", flush=True)
        return None


def make_chunks(timeline: dict) -> list[dict]:
    chunks: list[dict] = []
    for scene in timeline["cenas"]:
        local_start = 1
        while local_start <= scene["n"]:
            local_end = min(scene["n"], local_start + CHUNK_FRAMES - 1)
            global_start = scene["f0"] + local_start - 1
            global_end = scene["f0"] + local_end - 1
            chunks.append({
                "id": scene["id"],
                "n": scene["n"],
                "f0": scene["f0"],
                "f1": scene["f1"],
                "local_start": local_start,
                "local_end": local_end,
                "global_start": global_start,
                "global_end": global_end,
                "name": f"s{scene['id']:02d}-g{global_start:05d}-{global_end:05d}",
            })
            local_start = local_end + 1
    return chunks


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-whisper", action="store_true", help="usa sincronização proporcional; útil para testes")
    args = parser.parse_args()
    if not AUDIO_SOURCE.is_file() or AUDIO_SOURCE.stat().st_size == 0:
        raise FileNotFoundError(f"Áudio ausente/vazio: {AUDIO_SOURCE}")
    WORK.mkdir(parents=True, exist_ok=True)
    audio_final = WORK / "narracao.wav"
    silence_filter = (
        "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.06,areverse,"
        "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.10,areverse"
    )
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(AUDIO_SOURCE),
        "-af", silence_filter, "-ar", "44100", "-ac", "1", str(audio_final),
    ], check=True)
    duration = float(run([
        "ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(audio_final)
    ]))
    words = None if args.no_whisper else transcribe_words(audio_final)
    timeline = sincronia.calcular_tempos(roteiro.CENAS, duration, FPS, words)
    chunks = make_chunks(timeline)
    if sum(c["local_end"] - c["local_start"] + 1 for c in chunks) != timeline["total_frames"]:
        raise RuntimeError("A matriz de blocos não cobre exatamente todos os frames")
    if duration > 60:
        print(f"AVISO: a narração dura {duration:.2f}s; verifique o limite pretendido de 60s.", flush=True)
    manifest = {
        "fps": FPS, "width": WIDTH, "height": HEIGHT, "samples": SAMPLES,
        "chunk_frames": CHUNK_FRAMES, "duration_audio": duration,
        "total_frames": timeline["total_frames"], "timeline": timeline, "chunks": chunks,
    }
    (WORK / "tempos.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")
    (WORK / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Duração de áudio: {duration:.2f}s | vídeo: {timeline['total_frames']} frames @ {FPS} fps", flush=True)
    print(f"Qualidade máxima: {WIDTH}x{HEIGHT}, {SAMPLES} samples | blocos: {len(chunks)} x até {CHUNK_FRAMES} frames", flush=True)
    gh_output = os.environ.get("GITHUB_OUTPUT")
    if gh_output:
        with open(gh_output, "a", encoding="utf-8") as out:
            out.write("matrix=" + json.dumps(chunks, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
