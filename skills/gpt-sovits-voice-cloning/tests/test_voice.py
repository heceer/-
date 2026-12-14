"""No weights, private recordings, network or GPU needed."""
from pathlib import Path
import json
import sys
import tempfile
import unittest
import numpy as np

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "scripts"))
from voice_profile import lesson, load, params
from narrate import evaluate, prepare
from master import stamp, boundaries, finish


class VoiceTests(unittest.TestCase):
    def setUp(self):
        self.rows = lesson(BASE / "templates/lesson.json")
        self.profile = load(BASE / "templates/profile.example.json")

    def test_single_reference(self):
        seen = set()
        for row in self.rows:
            opt = params(self.profile, row, 22)
            seen.add(opt["ref_audio_path"])
            self.assertNotIn("aux_ref_audio_paths", opt)
            self.assertEqual((opt["speed_factor"], opt["text_split_method"]), (1., "cut0"))
            self.assertAlmostEqual(opt["temperature"], .98 if row["emotion"] in ("question", "contrast") else .96)
        self.assertEqual(len(seen), 4)

    def test_homophone_keyword_is_required(self):
        row = self.rows[0]
        check = evaluate(row, row["text"].replace("答案", "答岸"))
        self.assertGreaterEqual(check["score"], .96)
        self.assertIn("答案", check["missing"])
        self.assertFalse(check["passed"])

    def test_low_score_with_all_keys(self):
        self.assertFalse(evaluate(self.rows[0], "答案第一步")["passed"])

    def test_numbers_in_speech_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp)/"bad.json"
            self.rows[0]["lines"][0][0] = "看了3遍"
            bad.write_text(json.dumps(self.rows), encoding="utf8")
            with self.assertRaises(ValueError):
                lesson(bad)

    def test_pauses(self):
        for ms in (200, 260, 265, 450):
            speech = np.full(48000, .2, dtype="float32")
            clip = prepare(np.concatenate([speech, np.zeros(ms*48), speech]))
            self.assertEqual(len(clip), 96000 + (140 if ms > 260 else ms)*48)
            self.assertEqual((clip[0], clip[-1]), (0., 0.))

    def test_syllable_boundary(self):
        audio = np.ones(96000, dtype="float32")
        audio[66500:68400] = 0
        lines = [("七千七百六十八", "7,768"), ("好了吗", "好了吗")]
        cuts = boundaries(audio, lines, lambda y: len(y)//9600)
        self.assertLess(abs(cuts[1]-67200), 1000)
        self.assertEqual(stamp(48000*60+24000), "00:01:00,500")

    def test_no_partial_join(self):
        with self.assertRaises(ValueError):
            finish({}, self.rows, [{"passed": False}]*4, None, None, None)


if __name__ == "__main__":
    unittest.main()
