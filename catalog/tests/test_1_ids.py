"""문제 1 ID 검사 — 문제 1 테스트의 주석 · 매핑 · 함수 이름 · 「경우」 줄이 서로 맞는지 본다(공통 로직: catalog/tests/ids.py).

문제 2 · 3과 같은 기준을 CATALOG · COMMON 기능에 적용한다:
    주석 ID ↔ 매핑(notes/FEATURE_MAP.md) ↔ 함수 이름, 그리고 주석 `# 경우:` 줄 ↔ 매핑 `(경우 → 정답)` 괄호.
아래 「검사기 확인」은 검사기가 틀린 입력은 잡고 맞는 입력은 통과시키는지 본다.
"""

from django.test import SimpleTestCase

from catalog.tests import ids

HEAD = "| 기능 ID | 기능 | 코드 | 테스트 | 검증 기준 |\n|---|---|---|---|---|\n"
ROW = "| F-CATALOG-004 | 기능 | 코드 | T-CATALOG-004-FUNC-001 → test_a ({case}) | R4 |"


def rows_of(*lines):
    return ids.parse_map(HEAD + "\n".join(lines))


def comment(case, tid="T-CATALOG-004-FUNC-001", fid="F-CATALOG-004", name="test_a"):
    return {"tid": tid, "fid": fid, "name": name, "case": case, "file": "catalog/tests/test_x.py"}


class RealMapProblem1Tests(SimpleTestCase):
    def test_problem1_comments_map_names_and_cases_match(self):
        problems = ids.check_all(domains=("CATALOG", "COMMON"), case_domains=("CATALOG", "COMMON"))
        self.assertEqual(problems, [], "문제 1의 주석 · 매핑이 어긋난 곳:\n" + "\n".join(problems))

    def test_every_problem1_test_function_has_a_mapped_id(self):
        # 문제 1 테스트 파일의 함수는 하나도 빠짐없이 주석 ID가 있고 매핑에 있다(함수 수가 늘면 여기서 걸린다)
        mapped = {name for row in ids.load_rows() if row["id"].startswith(("F-CATALOG-", "F-COMMON-"))
                  for _tid, name in row["tests"]}
        in_files = set()
        for file in ("test_1_features.py", "test_1_problem.py", "test_smoke.py"):
            in_files |= set(ids.test_functions((ids.TEST_DIRS[0] / file).read_text(encoding="utf-8")))
        self.assertEqual(in_files - mapped, set(), "문제 1 테스트 파일에는 있는데 매핑에 없는 함수")
        self.assertEqual(mapped - in_files, set(), "매핑에는 있는데 문제 1 테스트 파일에 없는 함수")


class CheckerCasesTests(SimpleTestCase):
    def test_matching_comment_and_map_pass(self):
        rows = rows_of(ROW.format(case="재고 0개 → 「품절」"))
        self.assertEqual(ids.check_cases(rows, [comment("재고 0개 → 「품절」")], ("CATALOG",)), [])

    def test_comment_without_case_line_is_caught(self):
        rows = rows_of(ROW.format(case="재고 0개 → 「품절」"))
        problems = ids.check_cases(rows, [comment(None)], ("CATALOG",))
        self.assertEqual(len(problems), 1)
        self.assertIn("# 경우:", problems[0])

    def test_map_without_case_parenthesis_is_caught(self):
        rows = rows_of("| F-CATALOG-004 | 기능 | 코드 | T-CATALOG-004-FUNC-001 → test_a | R4 |")
        problems = ids.check_cases(rows, [comment("재고 0개 → 「품절」")], ("CATALOG",))
        self.assertEqual(len(problems), 1)
        self.assertIn("매핑", problems[0])

    def test_case_text_that_differs_is_caught(self):
        rows = rows_of(ROW.format(case="재고 0개 → 「품절」"))
        problems = ids.check_cases(rows, [comment("재고 1개 → 「1개」")], ("CATALOG",))
        self.assertEqual(len(problems), 1)
        self.assertIn("다르다", problems[0])

    def test_case_without_arrow_is_caught(self):
        rows = rows_of(ROW.format(case="재고 0개"))
        problems = ids.check_cases(rows, [comment("재고 0개")], ("CATALOG",))
        self.assertEqual(len(problems), 2)  # 매핑 괄호 · 주석 줄 모두 「입력 → 정답」 꼴이 아니다

    def test_other_domains_are_not_checked_for_cases(self):
        rows = rows_of("| F-PRICING-004 | 기능 | 코드 | T-PRICING-004-FUNC-001 → test_a | P4 |")
        self.assertEqual(ids.check_cases(rows, [], ("CATALOG", "COMMON")), [])

    def test_row_without_tests_is_skipped(self):
        rows = rows_of("| F-CATALOG-004 | 기능 | 코드 | | R4 |")
        self.assertEqual(ids.check_cases(rows, [], ("CATALOG",)), [])


class CheckerParsingTests(SimpleTestCase):
    def test_map_entry_with_case_is_read_into_name_and_case(self):
        rows = rows_of(
            "| F-CATALOG-004 | 기능 | 코드 | T-CATALOG-004-FUNC-001 → test_a (영업 3 · 4 + 휴업 10 → 「7개」)<br>"
            "T-CATALOG-004-FUNC-002 → test_b | R4 |"
        )
        self.assertEqual(rows[0]["tests"], [("T-CATALOG-004-FUNC-001", "test_a"), ("T-CATALOG-004-FUNC-002", "test_b")])
        self.assertEqual(rows[0]["cases"], {"T-CATALOG-004-FUNC-001": "영업 3 · 4 + 휴업 10 → 「7개」",
                                            "T-CATALOG-004-FUNC-002": None})
        self.assertEqual(rows[0]["malformed"], [])

    def test_case_with_nested_parentheses_is_read_whole(self):
        rows = rows_of(ROW.format(case="재료 3개(밀가루 · 버터 · 달걀) → 「달걀, 밀가루, 버터」"))
        self.assertEqual(rows[0]["cases"]["T-CATALOG-004-FUNC-001"], "재료 3개(밀가루 · 버터 · 달걀) → 「달걀, 밀가루, 버터」")

    def test_case_line_between_feature_line_and_def_is_read(self):
        text = (
            "class T:\n"
            "    # 기능: 재고 (R4) · F-CATALOG-004 · T-CATALOG-004-FUNC-001\n"
            "    # 경우: 재고 0개 → 「품절」\n"
            "    def test_a(self):\n"
            "        pass\n"
        )
        found = ids.scan_comments(text, "x.py")
        self.assertEqual([(f["tid"], f["fid"], f["name"], f["case"]) for f in found],
                         [("T-CATALOG-004-FUNC-001", "F-CATALOG-004", "test_a", "재고 0개 → 「품절」")])

    def test_feature_line_without_case_line_gives_none(self):
        text = "    # 기능: 재고 (R4) · F-CATALOG-004 · T-CATALOG-004-FUNC-001\n    def test_a(self):\n        pass\n"
        self.assertIsNone(ids.scan_comments(text, "x.py")[0]["case"])

    def test_blank_line_between_comment_and_def_loses_the_function(self):
        text = "    # 기능: 재고 (R4) · F-CATALOG-004 · T-CATALOG-004-FUNC-001\n    # 경우: 재고 0개 → 「품절」\n\n    def test_a(self):\n        pass\n"
        self.assertIsNone(ids.scan_comments(text, "x.py")[0]["name"])
