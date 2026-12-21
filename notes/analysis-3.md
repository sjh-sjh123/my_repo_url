# 문제 3 원인 분석 — 받으면 안 되는 픽업 예약

코드는 고치지 않았다. 담당 서브에이전트가 `analyze-cause` 절차로 분석한 보고를 메인 대화가 옮겨 적었다. 핵심 줄(`reservations/views.py:47-70`, `models.py:14`)은 메인이 코드를 열어 다시 확인했다.
읽은 것: `docs/request-3.md` · `docs/rules-3.md` · `notes/problems.md` 「요청 3」 · `harness/CONTRACT-3.md` 「재현」 · `notes/keep-3.md`(기능 줄은 예시 하나뿐).

## 1. 경로

`/reservations/new/` → `reservations/urls.py:8` → `reservations/views.py:reservation_new`(18~84): 입력 해석(30~39) → 규칙 판단(47~70) → 저장과 알림(78~84).
설정은 `bakery/settings.py:59`(TIME_ZONE=Asia/Seoul) · `:61`(USE_TZ=True) · `:72-76`(RESERVATION_*). 템플릿 `templates/reservations/new.html` · `done.html`은 `reservations/status.py:daily_status`로 현황 표를 그릴 뿐 판단하지 않는다.

## 2. 코드로 세 결과 재현

- **월요일 예약이 받아진다**: `views.py:51`은 `int(pickup_date.strftime("%w"))`를 `setting.closed_weekday`와 비교한다. `%w`는 0=일요일 · 1=월요일이다. 그런데 `closed_weekday`는 0=월요일이다(`reservations/models.py:14` help_text, 테스트 도구 `reservations/tests/flow.py:5`와 seed `reservations/seeding.py:34`가 본점을 0으로 만든다). 12-07(월)은 `%w`=1이라 0과 달라 휴무 검사를 통과하고 나머지 규칙도 통과해 「예약 완료」가 된다.
- **일요일은 거절되고 문구가 「월요일」이다**: 12-06(일)은 `%w`=0이라 0과 같아 거절한다. 문구는 `WEEKDAYS[setting.closed_weekday]`(`views.py:52`)이고 `WEEKDAYS[0]`은 「월」이라 「선택한 날(월요일)은 본점 휴무일입니다.」가 나온다.
- **시각만 바꾸면 한도를 넘게 받아진다**: `views.py:65-68`은 `Reservation.objects.filter(store=store, product=product, pickup_at=pickup_at)`로 합계를 구한다. `pickup_at`은 날짜와 시각이 모두 같은 예약만 가리킨다. 11:00에 10개가 있고 12:00에 3개를 넣으면 `already`=0이라 0+3>12가 거짓이고 거절하지 않는다.
- **규칙과 같게 나온 두 경우도 같은 코드로 설명된다**: 11:00에 10개 + 11:00에 2개는 `pickup_at`이 같아 합계 10이 잡히고 12>12가 거짓이라 받는다. 12-03에 10개가 있을 때 12-02에 10개는 `pickup_at`이 달라 합계 0이라 받는다(날짜가 다르니 규칙으로도 받는 것이 맞다). 같은 시각에 한도를 넘으면 지금도 거절된다.

재현 5경우 중 2경우가 같다는 측정(`harness/results/3/measure-repro.json`)과 코드 계산이 모두 일치한다.

## 3. 한 원인인가 두 원인인가

**두 원인**이다. 같은 파일 같은 함수 안의 서로 다른 줄이다.

| 증상 | 규칙 | 틀어지는 곳 | 설명 |
|---|---|---|---|
| 월요일 받음 · 일요일 거절 · 문구 「월요일」 | RP1 | `views.py:51` — `%w`(0=일)와 `closed_weekday`(0=월)의 요일 번호 체계가 다르다 | `views.py:52`는 문제가 없고 51줄의 결과를 그대로 말한다 |
| 시각이 다르면 한도를 넘게 받음 | RP6 | `views.py:66` — `pickup_at=pickup_at`(날짜+시각이 같은 것만 합산) | 합계 범위를 「그날」이 아니라 「그 시각」으로 좁힌다 |

두 줄은 서로 다른 변수를 쓰고 서로의 결과에 영향을 주지 않는다. 하나를 고쳐도 다른 증상은 그대로다. 휴무는 51줄 `elif`, 한도는 마지막 `else` 안이다(제약 1의 우선순위 순서).

## 4. 방법 두 가지 견주기

| 항목 | A (추천): `reservations/views.py`만 고친다 | B: 판단을 공용 헬퍼로 옮긴다(`models.py` 또는 `status.py`에 함수) |
|---|---|---|
| 바꾸는 파일 | 1개 | 3개 이상 |
| 내용 | 휴무 비교를 `pickup_date.weekday()`(0=월)로, 합계를 서울 시각 기준 그날 하루 범위로 | 같은 수정을 헬퍼로 빼 두 곳에서 부른다 |
| 화면 값이 바뀔 위험 | 낮음. 안내 문구 · 우선순위 · 숫자는 그대로 | 중간. `status.py`(예약 현황 표)까지 건드려 표시 값이 바뀔 수 있다 |
| 함께 영향받는 곳 | 없음 | 예약 현황 표 |

A를 추천한다. 주의: 한도 합계에 `pickup_at__date`를 쓰면 안 된다. `USE_TZ=True`라 UTC 날짜로 잘려 08:00 서울 예약이 전날로 센다(담당은 `status.py:19-20` 주석을 근거로 들었다). 서울 시각의 그날 00:00 이상 · 다음 날 00:00 미만 범위(`timezone.make_aware`)로 모은다. 휴무 문구의 `WEEKDAYS[closed_weekday]`는 51줄이 고쳐지면 맞게 나오므로 따로 고치지 않는다.

## 5. 영향 범위

- `reservations/views.py:reservation_new`는 `/reservations/new/` 한 주소에서만 호출된다(`urls.py:8`). 함께 영향받는 다른 화면은 없다.
- 「예약 현황」 표(`status.py:daily_status`)는 이미 서울 날짜로 묶고(`status.py:25`) 판단하지 않는다. 고치지 않는다.
- 같은 함수의 나머지 판단(RP5 · RP4 · RP2 · RP3)과 저장 · 알림은 건드리지 않지만 같은 파일이므로 회귀 테스트로 지켜야 한다.
- `notes/keep-3.md`에는 예시 한 줄뿐이다. 영향받는 기능(OK · RP2~RP6 · PRIO)이 대부분 체크리스트에 없어 테스트 단계에서 더해야 하고, 휴무(RP1)와 한도(RP6) 경계는 정답 데이터셋이 필요하다.

## 6. 수정 파일 · 건드리지 않을 파일

- 수정 파일: `reservations/views.py`
- 건드리지 않을 파일: `reservations/models.py` · `reservations/status.py` · `reservations/urls.py` · `reservations/seeding.py` · `templates/reservations/` · `bakery/settings.py` · `catalog/` 전체 · 제공 테스트 도구 · `harness/*.py`

## 7. 확인하지 못한 것(추측)

- 서버를 띄워 화면으로 다시 재현하지 않았다. 코드 계산과 `CONTRACT-3.md`의 측정 결과만 대조했다.
- `harness/problems/p3_pickup.py`의 뮤테이션은 읽지 않았다.
- 본점 외 매장의 휴무 요일 값(`reservations/seeding.py`)은 자세히 열지 않았다. 다른 매장도 0=월 체계일 것으로 본다(추측).
- 한도 합계의 서울 시각 범위가 UTC 날짜 문제를 피한다는 설명은 담당이 `status.py` 주석에서 읽은 것이며, 메인이 그 주석을 다시 열어 확인하지는 않았다.
