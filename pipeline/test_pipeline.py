import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prepare
import roteiro
import sincronia


class TimelineTests(unittest.TestCase):
    def test_maximum_quality_settings(self):
        self.assertEqual((prepare.WIDTH, prepare.HEIGHT, prepare.SAMPLES), (1080, 1920, 48))
        self.assertEqual(prepare.FPS, 25)

    def test_chunks_cover_each_scene_without_gaps_or_overlap(self):
        timeline = sincronia.calcular_tempos(roteiro.CENAS, 30.0, prepare.FPS)
        chunks = prepare.make_chunks(timeline)
        self.assertGreater(len(chunks), 1)
        self.assertEqual(sum(c["local_end"] - c["local_start"] + 1 for c in chunks), timeline["total_frames"])
        for scene in timeline["cenas"]:
            parts = [c for c in chunks if c["id"] == scene["id"]]
            self.assertEqual(parts[0]["local_start"], 1)
            self.assertEqual(parts[-1]["local_end"], scene["n"])
            for left, right in zip(parts, parts[1:]):
                self.assertEqual(left["local_end"] + 1, right["local_start"])
                self.assertEqual(left["global_end"] + 1, right["global_start"])

    def test_chunk_size_respects_per_job_limit(self):
        timeline = sincronia.calcular_tempos(roteiro.CENAS, 30.0, prepare.FPS)
        chunks = prepare.make_chunks(timeline)
        self.assertTrue(all(1 <= c["local_end"] - c["local_start"] + 1 <= prepare.CHUNK_FRAMES for c in chunks))


if __name__ == "__main__":
    unittest.main()
