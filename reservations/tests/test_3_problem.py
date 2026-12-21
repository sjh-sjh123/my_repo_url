"""문제 3 재현 테스트 — 받으면 안 되는 픽업 예약 (고치기 전에는 실패가 정상, 고친 뒤 통과).

맞다고 볼 값은 업무 규칙(docs/rules-3.md)으로 계산한 값이다. 지금 화면의 결과(월요일 예약 완료 · 한도를 넘긴 예약 완료)를 베끼지 않았다.
지금 시각은 2026-12-01(화) 14:00(서울 시각)에 고정한다. 준비 · 요청 · 확인은 test_3_features.py의 PickupShop을 쓴다.
"""

from django.test import TestCase

from reservations.tests.test_3_features import DONE, PickupShop, msg_left


class PickupProblemTests(PickupShop, TestCase):
    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-001
    def test_c1_closed_weekday_declined_other_days_accepted(self):
        # Given 정답 데이터셋: 매장 · 픽업 날짜 · 시각 → 화면 결과 (본점 월요일 휴무, 강남점 일요일 휴무)
        closed_main = "선택한 날(월요일)은 본점 휴무일입니다."
        closed_gangnam = "선택한 날(일요일)은 강남점 휴무일입니다."
        rows = [
            ("본점", "2026-12-07", "11:00", closed_main),  # 월요일은 거절
            ("본점", "2026-12-06", "11:00", DONE),  # 일요일은 본점 휴무가 아니라 받음
            ("본점", "2026-12-08", "11:00", DONE),  # 화요일은 받음
            ("본점", "2026-12-07", "19:45", closed_main),  # 월요일 + 영업시간 밖 → 휴무 안내가 먼저
            ("강남점", "2026-12-06", "11:00", closed_gangnam),  # 일요일 휴무 매장: 일요일은 거절
            ("강남점", "2026-12-07", "11:00", DONE),  # 일요일 휴무 매장: 월요일은 받음
        ]
        for store, date, time, expected in rows:
            with self.subTest(store=store, date=date, time=time):
                self.fresh()
                result = self.ask(date, time, 2, store=store)  # When
                self.assert_screen(result, expected)  # Then

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-001
    def test_c2_daily_limit_counts_whole_day(self):
        # Given 정답 데이터셋: 본점 호두 깜빠뉴 한도 12 · 이미 있는 예약 · 이번 요청 → 화면 결과
        rows = [
            ([("2026-12-02 11:00", 10)], "12:00", 3, msg_left(2)),  # 다른 시각 10+3=13 한 칸 넘음
            ([("2026-12-02 11:00", 10)], "12:00", 2, DONE),  # 다른 시각 10+2=12 한도를 딱 채움
            ([("2026-12-02 08:00", 10)], "11:00", 3, msg_left(2)),  # 서울 아침 8시 예약도 그날 합계
            ([("2026-12-02 19:30", 10)], "11:00", 3, msg_left(2)),  # 마감 직전 예약도 그날 합계
        ]
        for existing, time, quantity, expected in rows:
            with self.subTest(existing=existing, time=time, quantity=quantity):
                self.fresh(existing)
                result = self.ask("2026-12-02", time, quantity)  # When
                self.assert_screen(result, expected)  # Then
