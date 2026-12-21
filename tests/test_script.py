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
        cls.cfg["compliance"].update({"sales_type": "대면", "address": "서울특별시 마포구 시험로 1",
                                      "phone": "02-0000-0000", "recruiter": "홍길동"})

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


class ComplianceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = config.load("gold")
        cls.cfg["compliance"].update({"sales_type": "대면", "address": "서울특별시 마포구 시험로 1",
                                      "phone": "02-0000-0000", "recruiter": "홍길동"})

    def _errs(self, text):
        sc = copy.deepcopy(SAMPLE)
        sc["scenes"][3]["lines"][0] = text
        return script.validate(sc, self.cfg)

    def test_blocks_company_rules(self):
        for bad, cat in [("정규직으로 채용합니다", "고용 형태"), ("삼성생명 사례를 보면", "보험회사명"),
                         ("연합형 GA와 달리", "비방"), ("보험료 폭탄이 옵니다", "자극적"),
                         ("업계 최고 조건", "단정"), ("다이렉트 비교", "다이렉트")]:
            errs = self._errs(bad)
            self.assertTrue(any(cat in e for e in errs), (bad, errs))

    def test_own_company_ok(self):
        self.assertEqual(self._errs("굿리치 교육 과정을 확인하세요"), [])

    def test_caption_notice(self):
        cap = script.build_caption(SAMPLE, self.cfg)
        self.assertIn("제2006038313호", cap)
        self.assertIn("위촉직 보험설계사", cap)
        self.assertIn("1,200%룰", cap)
        self.assertIn("심의 후 기재", cap)
        self.assertIn("원출처", cap)
        rv = {"number": "리치-준법-2026-1234-5678-광고", "from": "2026-12-22", "to": "2027-12-21"}
        cap2 = script.build_caption(SAMPLE, self.cfg, rv)
        self.assertIn("리치-준법-2026-1234-5678-광고 (2026-12-22 ~ 2027-12-21)", cap2)

    def test_missing_notice_fields(self):
        cfg = config.load("gold")
        cfg["compliance"]["phone"] = ""
        errs = script.validate(SAMPLE, cfg)
        self.assertTrue(any("필수안내" in e for e in errs))

    def test_needs_original_source(self):
        sc = copy.deepcopy(SAMPLE)
        del sc["announce"]["title"]
        self.assertTrue(any("원출처" in e for e in script.validate(sc, self.cfg)))
