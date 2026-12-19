import unittest
from datetime import datetime, timedelta

from engine import config, topics
from engine.news import KST
from engine.textutil import normalize_abbr, tokens

NOW = datetime(2026, 12, 18, 10, 0, tzinfo=KST)  # 금요일(모집질서·제재)


def art(title, days=1, domain="yna.co.kr", url=None, desc=""):
    return {
        "title": title, "description": desc, "domain": domain,
        "url": url or f"https://{domain}/n/{abs(hash(title + domain)) % 10**8}",
        "pub_date": (NOW - timedelta(days=days)).isoformat(),
    }


class TopicTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = config.load("gold")
        cls.abbr = cls.cfg["topic_review"]["abbreviations"]

    def test_abbreviation(self):
        self.assertIn("금융소비자보호법", normalize_abbr("금소법 위반", self.abbr))
        self.assertIn("규제", tokens("규제를 강화한다"))

    def test_consumer_and_event_rejected(self):
        arts = [art("실손 청구법 총정리, 이것만 알면 끝"),
                art("A생명, 연말 사회공헌 봉사활동 진행"),
                art("B보험 목표주가 상향")]
        res = topics.review(arts, self.cfg, [], NOW)
        self.assertEqual(res["passed"], [])
        self.assertEqual(len(res["rejected"]), 3)

    def test_old_rejected(self):
        res = topics.review([art("GA 부당승환 제재 강화", days=15)], self.cfg, [], NOW)
        self.assertEqual(res["passed"], [])
        self.assertIn("14일", res["rejected"][0]["reason"])

    def test_sanction_passes_and_clusters(self):
        arts = [
            art("금감원, 대형 GA 3곳 부당승환 적발…과태료 2억 부과", 0.5, "yna.co.kr"),
            art("금융감독원 GA 3곳 부당승환 적발, 과태료 2억원", 0.6, "news1.kr"),
            art("부당승환 적발 GA 3곳에 과태료…설계사 업무정지", 0.7, "kbanker.co.kr"),
            art("보험사 연말 시상식 개최", 1),
        ]
        res = topics.review(arts, self.cfg, [], NOW)
        self.assertEqual(len(res["passed"]), 1, res)
        top = res["passed"][0]
        self.assertEqual(len(top["articles"]), 3)
        self.assertGreaterEqual(top["score"], 80)
        self.assertEqual(top["series"], "모집질서·제재")

    def test_history_blocks_same_issue(self):
        hist = [{"title": "금감원, 대형 GA 3곳 부당승환 적발…과태료 2억 부과",
                 "url": "https://x/1", "pub_date": (NOW - timedelta(days=5)).isoformat()}]
        arts = [art("부당승환 적발 GA 과태료 2억, 업계 긴장", 0.5)]
        res = topics.review(arts, self.cfg, hist, NOW)
        self.assertEqual(res["passed"], [])
        self.assertIn("이미 만든 소재", res["rejected"][0]["reason"])

    def test_no_topic_message(self):
        res = topics.review([art("보험 용어 풀이: 해지환급금이란")], self.cfg, [], NOW)
        self.assertIn("오늘은 소재 없음", topics.summary_text(res))


if __name__ == "__main__":
    unittest.main()
