"""ID 검사 공통 로직 — notes/FEATURE_MAP.md 와 테스트 주석의 ID가 맞는지 본다.

    catalog/tests/test_2_ids.py · reservations/tests/test_3_ids.py 가 불러 쓴다(이 파일은 테스트로 수집되지 않는다).

ID 형식(CLAUDE.md 「이름 규칙」):
    기능   F-{DOMAIN}-{NNN}
    테스트 T-{DOMAIN}-{NNN}-{TYPE}-{NNN}     앞 NNN = 그 기능의 번호

검사하는 것:
    형식       ID 모양 · 테스트 ID의 DOMAIN · 앞 번호가 그 행의 기능 ID와 같다
    중복       기능 ID · 테스트 ID(매핑 안 · 주석 안)가 겹치지 않는다
    어긋남     매핑의 테스트 이름이 실제 테스트 함수에 있다 · 주석에 ID가 있는 테스트는 매핑과 같다
               · 지정한 DOMAIN의 매핑 테스트는 주석에도 ID가 있다
    경우       지정한 DOMAIN(case_domains)의 테스트는 주석에 `# 경우: 입력 → 정답` 줄이 있고,
               매핑 테스트 칸의 `(경우 → 정답)` 괄호와 글자가 같다
테스트 칸이 빈 행(아직 테스트를 만들기 전인 기능)은 모든 검사에서 건너뛴다.

테스트 위 주석 꼴(CLAUDE.md 「테스트 표준」 5번)과 매핑 테스트 칸 꼴:
    # 기능: 기능 이름 (R4) · F-CATALOG-004 · T-CATALOG-004-FUNC-001
    # 경우: 영업 3 · 4 + 휴업 10 → 「7개」
    T-CATALOG-004-FUNC-002 → test_r4_open_stores_only (영업 3 · 4 + 휴업 10 → 「7개」)
"""

import re
from collections import Counter
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
MAP_FILE = APP / "notes" / "FEATURE_MAP.md"
TEST_DIRS = [APP / "catalog" / "tests", APP / "reservations" / "tests"]

DOMAINS = ("CATALOG", "PRICING", "PICKUP", "COMMON")
TYPES = ("FUNC", "REG", "INT", "PERF")

FEATURE_ID = re.compile(r"F-(CATALOG|PRICING|PICKUP|COMMON)-(\d{3})")
TEST_ID = re.compile(r"T-(CATALOG|PRICING|PICKUP|COMMON)-(\d{3})-(FUNC|REG|INT|PERF)-(\d{3})")
LOOSE_FEATURE = re.compile(r"F-[A-Za-z]+-\d+")  # 모양이 틀려도 ID로 보이는 글자(틀린 것을 잡으려고)
LOOSE_TEST = re.compile(r"T-[A-Za-z]+-\d+-[A-Za-z]+-\d+")
MAP_TEST_ENTRY = re.compile(r"^(\S+)\s*→\s*(\S+?)(?:\s*\((.+)\))?$")  # T-… → 이름 (경우 → 정답)
DEF_TEST = re.compile(r"^\s*def (test_\w+)\(")
CASE_LINE = re.compile(r"^\s*#\s*경우:\s*(.*\S)\s*$")


def parse_map(text):
    """매핑 표의 기능 행을 읽는다. 한 행: {id, feature, code, tests: [(테스트 ID, 이름)], cases: {테스트 ID: 경우 또는 None},
    contract, malformed: [...]}.

    테스트 칸은 `T-… → 이름 (경우 → 정답)`을 `<br>`로 나눠 적는다(괄호는 없어도 읽는다). 칸이 비어 있으면 tests는 빈 목록이다.
    """
    rows = []
    for line in text.splitlines():
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if not cells or not cells[0].startswith("F-"):
            continue
        cells += [""] * (5 - len(cells))
        tests, cases, malformed = [], {}, []
        for entry in filter(None, (part.strip() for part in cells[3].split("<br>"))):
            found = MAP_TEST_ENTRY.match(entry)
            if found:
                tests.append((found.group(1), found.group(2)))
                cases[found.group(1)] = found.group(3)
            else:
                malformed.append(entry)
        rows.append({"id": cells[0], "feature": cells[1], "code": cells[2], "tests": tests, "cases": cases,
                     "contract": cells[4], "malformed": malformed})
    return rows


def scan_comments(text, file="(입력)"):
    """테스트 바로 위 주석에서 ID를 읽는다. [{tid, fid, name, case, file}].

    ID가 든 `# 기능:` 줄에서 시작해, 이어지는 주석 줄(`# 경우:` 줄 포함)을 지나 처음 만나는 줄이 `def test_…`이면 그 이름을 쓴다.
    `# 경우:` 줄이 없으면 case는 None이다.
    """
    found, lines = [], text.splitlines()
    for i, line in enumerate(lines):
        if not line.strip().startswith("#"):
            continue
        tids = LOOSE_TEST.findall(line)
        if not tids:
            continue
        fids = LOOSE_FEATURE.findall(line)
        case, j = None, i + 1
        while j < len(lines) and lines[j].strip().startswith("#"):
            case_line = CASE_LINE.match(lines[j])
            if case_line and case is None:
                case = case_line.group(1)
            j += 1
        following = DEF_TEST.match(lines[j]) if j < len(lines) else None
        for tid in tids:
            found.append({"tid": tid, "fid": fids[0] if fids else None,
                          "name": following.group(1) if following else None, "case": case, "file": file})
    return found


def test_functions(text):
    """파일 안의 테스트 함수 이름 목록."""
    return [match.group(1) for match in (DEF_TEST.match(line) for line in text.splitlines()) if match]


def load_rows():
    return parse_map(MAP_FILE.read_text(encoding="utf-8"))


def load_tests():
    """(주석 목록, 테스트 함수 이름 집합) — 두 앱의 tests 폴더의 test_*.py 전부."""
    comments, functions = [], set()
    for folder in TEST_DIRS:
        for file in sorted(folder.glob("test_*.py")):
            text = file.read_text(encoding="utf-8")
            comments += scan_comments(text, f"{file.parent.parent.name}/tests/{file.name}")
            functions |= set(test_functions(text))
    return comments, functions


def check_format(rows):
    problems = []
    for row in rows:
        fid = row["id"]
        feature = FEATURE_ID.fullmatch(fid)
        if not feature or feature.group(2) == "000":
            problems.append(f"기능 ID 형식이 틀리다: {fid} (F-{{DOMAIN}}-{{001부터 세 자리}} 꼴이어야 한다)")
        for raw in row["malformed"]:
            problems.append(f"{fid}: 테스트 칸 항목이 「T-… → 이름」 꼴이 아니다: {raw}")
        for tid, name in row["tests"]:
            test = TEST_ID.fullmatch(tid)
            if not test or test.group(2) == "000" or test.group(4) == "000":
                problems.append(f"{fid}: 테스트 ID 형식이 틀리다: {tid} (T-{{DOMAIN}}-{{NNN}}-{{TYPE}}-{{NNN}})")
            elif feature and (test.group(1), test.group(2)) != (feature.group(1), feature.group(2)):
                problems.append(f"{fid}: 테스트 ID {tid}의 DOMAIN · 기능 번호가 이 기능과 다르다")
            if not name.startswith("test_"):
                problems.append(f"{fid}: 테스트 이름이 test_ 로 시작하지 않는다: {name}")
    return problems


def check_duplicates(rows, comments):
    problems = []
    for fid, n in Counter(row["id"] for row in rows).items():
        if n > 1:
            problems.append(f"기능 ID가 겹친다: {fid} ({n}번)")
    for tid, n in Counter(tid for row in rows for tid, _ in row["tests"]).items():
        if n > 1:
            problems.append(f"매핑의 테스트 ID가 겹친다: {tid} ({n}번)")
    for tid, n in Counter(item["tid"] for item in comments).items():
        if n > 1:
            problems.append(f"테스트 주석의 ID가 겹친다: {tid} ({n}번)")
    return problems


def check_map_vs_tests(rows, comments, functions, domains=()):
    """매핑 ↔ 테스트 주석 · 테스트 함수. domains에 든 기능은 매핑의 모든 테스트에 주석 ID가 있어야 한다."""
    problems = []
    in_map = {tid: (row, name) for row in rows for tid, name in row["tests"]}
    by_tid = {}
    for item in comments:
        by_tid.setdefault(item["tid"], item)

    for row in rows:
        for tid, name in row["tests"]:  # 테스트 칸이 빈 행은 여기서 저절로 건너뛴다
            if name not in functions:
                problems.append(f"{row['id']}: 매핑의 테스트 {tid} → {name} 가 테스트 파일에 없다")
            if FEATURE_ID.fullmatch(row["id"]) and row["id"].split("-")[1] in domains and tid not in by_tid:
                problems.append(f"{row['id']}: 테스트 {tid} → {name} 위 주석에 ID가 없다")

    for item in comments:
        where = f"{item['file']} {item['name'] or '(아래에 def test_… 없음)'}"
        if item["tid"] not in in_map:
            problems.append(f"{where}: 주석의 {item['tid']} 가 매핑에 없다")
            continue
        row, name = in_map[item["tid"]]
        if item["name"] != name:
            problems.append(f"{where}: 주석 {item['tid']} 는 매핑에서 {name} 인데 아래 함수는 {item['name']}")
        if item["fid"] != row["id"]:
            problems.append(f"{where}: 주석의 기능 ID {item['fid']} 가 매핑의 {row['id']} 와 다르다")
    return problems


def check_cases(rows, comments, domains=()):
    """domains에 든 기능의 테스트는 주석의 `# 경우:` 줄과 매핑의 `(경우 → 정답)` 괄호가 모두 있고 글자가 같아야 한다."""
    problems = []
    by_tid = {}
    for item in comments:
        by_tid.setdefault(item["tid"], item)
    for row in rows:
        if not FEATURE_ID.fullmatch(row["id"]) or row["id"].split("-")[1] not in domains:
            continue
        for tid, name in row["tests"]:
            map_case = row["cases"].get(tid)
            item = by_tid.get(tid)
            where = f"{row['id']} {tid} → {name}"
            if not map_case:
                problems.append(f"{where}: 매핑 테스트 칸에 괄호로 「경우 → 정답」이 없다")
            elif "→" not in map_case:
                problems.append(f"{where}: 매핑의 괄호가 「입력 → 정답」 꼴이 아니다: {map_case}")
            if item is None:
                continue  # 주석 ID가 없는 것은 check_map_vs_tests가 알린다
            if not item.get("case"):
                problems.append(f"{where}: 위 주석에 「# 경우: 입력 → 정답」 줄이 없다")
            elif "→" not in item["case"]:
                problems.append(f"{where}: 주석의 「경우」 줄이 「입력 → 정답」 꼴이 아니다: {item['case']}")
            elif map_case and item["case"] != map_case:
                problems.append(f"{where}: 주석의 경우와 매핑의 경우가 다르다 — 주석 「{item['case']}」 · 매핑 「{map_case}」")
    return problems


def check_all(domains=(), case_domains=()):
    """실제 매핑 · 테스트 파일로 모든 검사를 돌려 문제 목록을 돌려준다(없으면 빈 목록).

    domains: 매핑의 모든 테스트에 주석 ID가 있어야 하는 DOMAIN. case_domains: 거기에 「경우」 줄까지 있어야 하는 DOMAIN.
    """
    rows = load_rows()
    comments, functions = load_tests()
    return (check_format(rows) + check_duplicates(rows, comments)
            + check_map_vs_tests(rows, comments, functions, domains) + check_cases(rows, comments, case_domains))
