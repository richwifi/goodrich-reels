import copy
import json
import unittest
from pathlib import Path

from engine import config, script
from engine.korean_num import for_display, for_speech

SAMPLE = json.loads((Path(__file__).parent / "fixtures" / "sample_script.json").read_text(encoding="utf-8"))


class NumberTest(unittest.TestCase):
    def test_speech(self):
        self.assertEqual(for_speech("1억 7,660만원"), "일억 칠천육백육십만 원")
        self.assertEqual(for_speech("GA 3곳"), "지에이 세 곳")
        self.assertEqual(for_speech("1200%룰"), "천이백 퍼센트룰")

    def test_display(self):
        self.assertEqual(for_display("설계사 12000명"), "설계사 12,000명")
        self.assertEqual(for_display("2026년"), "2026년")


class ScriptTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = config.load("gold")

    def test_sample_ok(self):
        self.assertEqual(script.validate(SAMPLE, self.cfg), [])
        cap = script.build_caption(SAMPLE, self.cfg)
        self.assertLessEqual(len(cap), 2200)
        self.assertIn("DM", cap)

    def test_unsourced_number(self):
        sc = copy.deepcopy(SAMPLE)
        sc["scenes"][3]["lines"].append("수수료 30% 감소")
        errs = script.validate(sc, self.cfg)
        self.assertTrue(any("사실 메모에 없는 숫자" in e for e in errs), errs)

    def test_forbidden(self):
        sc = copy.deepcopy(SAMPLE)
        sc["scenes"][4]["narration"] += " 지금 아니면 못 팝니다. 댓글로 연락처 남겨 주세요."
        errs = script.validate(sc, self.cfg)
        self.assertTrue(any("절판" in e for e in errs), errs)
        self.assertTrue(any("댓글" in e for e in errs), errs)

    def test_question_title_and_compliance(self):
        sc = copy.deepcopy(SAMPLE)
        sc["title"] = "수수료가 바뀐다면?"
        sc["scenes"][4]["lines"] = ["확인하세요"]
        sc["scenes"][4]["narration"] = "확인하세요."
        errs = script.validate(sc, self.cfg)
        self.assertTrue(any("질문형" in e for e in errs))
        self.assertTrue(any("준법감시" in e for e in errs))


if __name__ == "__main__":
    unittest.main()
