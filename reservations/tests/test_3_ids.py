"""문제 3 ID 검사 — 기능 · 테스트 ID가 형식 · 중복 · 매핑과 어긋나지 않는지 본다(공통 로직: catalog/tests/ids.py).

실제 매핑(notes/FEATURE_MAP.md)은 전체를 검사하고, 매핑과 테스트 주석의 대조는 PICKUP(문제 3) 기능에 적용한다.
테스트 칸이 빈 행(아직 테스트를 만들기 전인 기능)은 건너뛴다.
"""

from django.test import SimpleTestCase

from catalog.tests import ids

HEAD = "| 기능 ID | 기능 | 코드 | 테스트 | 검증 기준 |\n|---|---|---|---|---|\n"


class RealMapIdTests(SimpleTestCase):
    def test_ids_format_and_unique(self):
        rows = ids.load_rows()
        comments, _ = ids.load_tests()
        problems = ids.check_format(rows) + ids.check_duplicates(rows, comments)
        self.assertEqual(problems, [], "ID 형식 · 중복 문제:\n" + "\n".join(problems))

    def test_pickup_map_matches_test_comments(self):
        problems = ids.check_all(domains=("PICKUP",))
        self.assertEqual(problems, [], "매핑과 테스트 주석이 어긋난 곳:\n" + "\n".join(problems))


class CheckerCatchesPickupMistakesTests(SimpleTestCase):
    def test_pickup_row_without_comment_is_caught_and_empty_row_is_skipped(self):
        rows = ids.parse_map(HEAD + "\n".join([
            "| F-PICKUP-001 | 기능 | 코드 | T-PICKUP-001-FUNC-001 → test_rp1_closed_day | RP1 |",
            "| F-PICKUP-002 | 기능 | 코드 | | RP2 |",
        ]))
        problems = ids.check_map_vs_tests(rows, [], {"test_rp1_closed_day"}, domains=("PICKUP",))
        self.assertEqual(len(problems), 1)
        self.assertIn("F-PICKUP-001", problems[0])
