"""문제 2 ID 검사 — 기능 · 테스트 ID가 형식 · 중복 · 매핑과 어긋나지 않는지 본다(공통 로직: catalog/tests/ids.py).

실제 매핑(notes/FEATURE_MAP.md)은 전체를 검사하고, 매핑과 테스트 주석의 대조는 PRICING(문제 2) 기능에 적용한다.
테스트 칸이 빈 행(아직 테스트를 만들기 전인 기능)은 건너뛴다. 아래 「검사기 확인」은 검사기가 틀린 입력을 실제로 잡는지 본다.
"""

from django.test import SimpleTestCase

from catalog.tests import ids

HEAD = "| 기능 ID | 기능 | 코드 | 테스트 | 검증 기준 |\n|---|---|---|---|---|\n"


def rows_of(*lines):
    return ids.parse_map(HEAD + "\n".join(lines))


def comment(tid, fid, name, file="catalog/tests/test_x.py"):
    return {"tid": tid, "fid": fid, "name": name, "file": file}


class RealMapIdTests(SimpleTestCase):
    def test_ids_format_and_unique(self):
        rows = ids.load_rows()
        comments, _ = ids.load_tests()
        problems = ids.check_format(rows) + ids.check_duplicates(rows, comments)
        self.assertEqual(problems, [], "ID 형식 · 중복 문제:\n" + "\n".join(problems))

    def test_pricing_map_matches_test_comments(self):
        problems = ids.check_all(domains=("PRICING",))
        self.assertEqual(problems, [], "매핑과 테스트 주석이 어긋난 곳:\n" + "\n".join(problems))


class CheckerCatchesMistakesTests(SimpleTestCase):
    def test_bad_feature_id_format_is_caught(self):
        rows = rows_of("| F-PRICE-4 | 기능 | 코드 | | P4 |", "| F-PRICING-000 | 기능 | 코드 | | P5 |")
        self.assertEqual(len(ids.check_format(rows)), 2)

    def test_bad_test_id_is_caught(self):
        rows = rows_of(
            "| F-PRICING-004 | 기능 | 코드 | T-PRICING-005-FUNC-001 → test_a | P4 |",  # 기능 번호가 다르다
            "| F-PRICING-005 | 기능 | 코드 | T-PRICING-005-FUNCS-001 → test_b | P5 |",  # TYPE 모양이 틀리다
            "| F-PRICING-006 | 기능 | 코드 | T-PICKUP-006-FUNC-001 → test_c | P6 |",  # DOMAIN이 다르다
            "| F-PRICING-007 | 기능 | 코드 | T-PRICING-007-FUNC-001 test_d | P7 |",  # 화살표가 없다
        )
        self.assertEqual(len(ids.check_format(rows)), 4)

    def test_duplicate_ids_are_caught(self):
        rows = rows_of(
            "| F-PRICING-004 | 기능 | 코드 | T-PRICING-004-FUNC-001 → test_a | P4 |",
            "| F-PRICING-004 | 기능 | 코드 | T-PRICING-004-FUNC-001 → test_b | P4 |",
        )
        problems = ids.check_duplicates(rows, [comment("T-PRICING-004-FUNC-002", "F-PRICING-004", "test_a")] * 2)
        self.assertEqual(len(problems), 3)  # 기능 ID · 매핑의 테스트 ID · 주석의 테스트 ID

    def test_map_name_missing_in_tests_is_caught(self):
        rows = rows_of("| F-PRICING-004 | 기능 | 코드 | T-PRICING-004-FUNC-001 → test_missing | P4 |")
        self.assertEqual(len(ids.check_map_vs_tests(rows, [], {"test_other"})), 1)

    def test_comment_that_disagrees_with_map_is_caught(self):
        rows = rows_of("| F-PRICING-004 | 기능 | 코드 | T-PRICING-004-FUNC-001 → test_a | P4 |")
        functions = {"test_a", "test_b"}
        wrong_name = [comment("T-PRICING-004-FUNC-001", "F-PRICING-004", "test_b")]
        wrong_feature = [comment("T-PRICING-004-FUNC-001", "F-PRICING-005", "test_a")]
        not_in_map = [comment("T-PRICING-004-FUNC-009", "F-PRICING-004", "test_a")]
        for comments in (wrong_name, wrong_feature, not_in_map):
            with self.subTest(comments=comments):
                self.assertGreaterEqual(len(ids.check_map_vs_tests(rows, comments, functions)), 1)

    def test_missing_comment_is_caught_only_for_checked_domain(self):
        rows = rows_of("| F-PRICING-004 | 기능 | 코드 | T-PRICING-004-FUNC-001 → test_a | P4 |")
        self.assertEqual(ids.check_map_vs_tests(rows, [], {"test_a"}, domains=()), [])
        self.assertEqual(len(ids.check_map_vs_tests(rows, [], {"test_a"}, domains=("PRICING",))), 1)

    def test_row_without_tests_is_skipped(self):
        rows = rows_of("| F-PRICING-004 | 기능 | 코드 | | P4 |")
        self.assertEqual(ids.check_format(rows), [])
        self.assertEqual(ids.check_map_vs_tests(rows, [], set(), domains=("PRICING",)), [])

    def test_comment_is_read_with_the_function_below_it(self):
        text = "class T:\n    # 기능: 배너 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-001\n    def test_banner(self):\n        pass\n"
        found = ids.scan_comments(text, "x.py")
        self.assertEqual([(f["tid"], f["fid"], f["name"]) for f in found],
                         [("T-PRICING-004-FUNC-001", "F-PRICING-004", "test_banner")])
