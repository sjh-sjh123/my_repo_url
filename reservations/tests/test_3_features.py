"""문제 3 회귀 테스트 — 픽업 예약의 지킬 기능 (고치기 전후 모두 통과해야 한다).

맞다고 볼 값은 업무 규칙(docs/rules-3.md)으로 계산한 값이다. 지금 화면 값을 베끼지 않았다.
화면에 보이는 문구와 저장된 예약 · 알림 수로만 확인한다. 형식은 CLAUDE.md 「테스트 표준」을 따른다.
지금 시각은 2026-12-01(화) 14:00(서울 시각)에 고정한다(제공 도구 frozen_now).
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"
DONE = "예약 완료"
MSG_TIME = "픽업 시각은 08:00~19:30 사이여야 합니다."
MSG_LEAD = "픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다."
MSG_DAYS = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."
MSG_QTY = "한 번에 1~10개까지 예약할 수 있습니다."


def msg_left(n):
    return f"선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 {n}개)."


class PickupShop:
    """픽업 테스트가 함께 쓰는 준비(본점 12개 한도 · 강남점)와 화면 요청 · 확인. 재현 테스트도 이것을 불러 쓴다."""

    def setUp(self):
        self.stores = {
            "본점": make_pickup_store("본점", opens=8, closes=20, closed_weekday=0),  # 월요일 휴무
            "강남점": make_pickup_store("강남점", opens=8, closes=20, closed_weekday=6),  # 일요일 휴무
        }
        category = make_category("빵")
        self.products = {
            "walnut": make_product("호두 깜빠뉴", category, slug="walnut-campagne"),
            "milk": make_product("우유 식빵", category, slug="milk-loaf"),
        }
        DailyCapacity.objects.create(store=self.stores["본점"], product=self.products["walnut"], daily_limit=12)

    def fresh(self, existing=()):
        """행마다 예약을 비우고 그날 이미 있던 예약 [(픽업 일시, 수량[, 상품])]을 넣는다."""
        Reservation.objects.all().delete()
        for item in existing:
            when, quantity, *product = item
            Reservation.objects.create(
                store=self.stores["본점"], product=self.products[product[0] if product else "walnut"],
                quantity=quantity, pickup_at=at(when), created_at=at(NOW),
            )

    def ask(self, date, time, quantity, store="본점", product="walnut"):
        """지금(2026-12-01 14:00)에 예약 화면으로 요청한다."""
        self.before = saved_counts()
        with frozen_now(NOW):
            return reserve(self.client, self.stores[store], self.products[product].slug, quantity, date, time)

    def assert_screen(self, result, expected):
        """보이는 문구가 정답이고, 저장된 수가 맞다(받으면 예약 1 · 알림 1이 늘고, 거절이면 늘지 않는다)."""
        grew = 1 if expected == DONE else 0
        if expected == DONE:
            self.assertTrue(result["ok"], f"예약 완료여야 하는데 「{result['message']}」")
        else:
            self.assertEqual(result["message"], expected)
        after = saved_counts()
        self.assertEqual(after["reservations"] - self.before["reservations"], grew)
        self.assertEqual(after["notifications"] - self.before["notifications"], grew)


class PickupFeatureTests(PickupShop, TestCase):
    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) · F-PICKUP-001 · T-PICKUP-001-FUNC-001
    def test_ok_accepted_saves_reservation_and_notification(self):
        # Given 정답 데이터셋: (픽업 날짜, 시각, 수량) → 화면 결과
        for date, time, quantity, expected in [("2026-12-02", "11:00", 2, DONE)]:
            with self.subTest(date=date, time=time, quantity=quantity):
                self.fresh()
                result = self.ask(date, time, quantity)  # When 예약 화면에 요청한다
                self.assert_screen(result, expected)  # Then 예약 완료 · 예약 1건 · 알림 1건
                self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1})

    # 기능: 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2) · F-PICKUP-002 · T-PICKUP-002-FUNC-001
    def test_rp2_pickup_time_within_opening_hours(self):
        # Given 정답 데이터셋: 픽업 시각(12-02) → 화면 결과
        for time, expected in [("19:30", DONE), ("19:31", MSG_TIME), ("08:00", DONE), ("07:59", MSG_TIME)]:
            with self.subTest(time=time):
                self.fresh()
                result = self.ask("2026-12-02", time, 2)  # When
                self.assert_screen(result, expected)  # Then

    # 기능: 픽업은 지금부터 2시간 뒤부터 받는다 (RP3) · F-PICKUP-003 · T-PICKUP-003-FUNC-001
    def test_rp3_pickup_two_hours_ahead(self):
        # Given 정답 데이터셋: 지금이 14:00일 때 오늘 픽업 시각 → 화면 결과
        for time, expected in [("16:00", DONE), ("15:59", MSG_LEAD)]:
            with self.subTest(time=time):
                self.fresh()
                result = self.ask("2026-12-01", time, 2)  # When
                self.assert_screen(result, expected)  # Then

    # 기능: 픽업 날짜는 오늘부터 7일 이내만 받는다 (RP4) · F-PICKUP-004 · T-PICKUP-004-FUNC-001
    def test_rp4_pickup_date_within_seven_days(self):
        # Given 정답 데이터셋: 픽업 날짜(11:00) → 화면 결과
        for date, expected in [("2026-12-08", DONE), ("2026-12-09", MSG_DAYS), ("2026-11-30", MSG_DAYS)]:
            with self.subTest(date=date):
                self.fresh()
                result = self.ask(date, "11:00", 2)  # When
                self.assert_screen(result, expected)  # Then

    # 기능: 한 번에 1~10개만 받는다 (RP5) · F-PICKUP-005 · T-PICKUP-005-FUNC-001
    def test_rp5_quantity_one_to_ten(self):
        # Given 정답 데이터셋: 수량(12-02 11:00) → 화면 결과
        for quantity, expected in [(10, DONE), (11, MSG_QTY), (1, DONE), (0, MSG_QTY)]:
            with self.subTest(quantity=quantity):
                self.fresh()
                result = self.ask("2026-12-02", "11:00", quantity)  # When
                self.assert_screen(result, expected)  # Then

    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-001
    def test_rp6_daily_limit_declines_with_remaining(self):
        # Given 정답 데이터셋: 본점 호두 깜빠뉴 한도 12 · 이미 있는 예약 · 이번 요청 → 화면 결과
        rows = [
            ([("2026-12-02 11:00", 10)], "2026-12-02", "11:00", 2, DONE),  # 같은 시각 10+2=12 한도를 딱 채움
            ([("2026-12-02 11:00", 10)], "2026-12-02", "11:00", 3, msg_left(2)),  # 같은 시각 10+3=13 한 칸 넘음
            ([("2026-12-02 11:00", 12)], "2026-12-02", "11:00", 1, msg_left(0)),  # 한도가 가득 참
            ([("2026-12-03 11:00", 10)], "2026-12-02", "12:00", 10, DONE),  # 다른 날 예약은 세지 않음
            ([("2026-12-01 19:30", 10)], "2026-12-02", "08:00", 3, DONE),  # 전날 늦은 예약은 세지 않음(서울 날짜 경계)
            ([("2026-12-02 11:00", 10, "milk")], "2026-12-02", "11:00", 3, DONE),  # 다른 상품 예약은 세지 않음
        ]
        for existing, date, time, quantity, expected in rows:
            with self.subTest(existing=existing, time=time, quantity=quantity):
                self.fresh(existing)
                result = self.ask(date, time, quantity)  # When
                self.assert_screen(result, expected)  # Then

    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-001
    def test_prio_highest_priority_message_only(self):
        # Given 정답 데이터셋: 함께 어기는 입력 → 우선순위가 가장 높은 안내 하나
        rows = [
            ([], "2026-12-09", "11:00", 11, MSG_QTY),  # 수량(RP5) + 날짜 범위(RP4) → 수량
            ([], "2026-12-14", "11:00", 2, MSG_DAYS),  # 날짜 범위(RP4) + 월요일 휴무(RP1) → 날짜 범위
            ([], "2026-12-01", "07:00", 2, MSG_TIME),  # 영업시간(RP2) + 2시간 안(RP3) → 영업시간
            ([("2026-12-01 15:00", 10)], "2026-12-01", "15:00", 3, MSG_LEAD),  # 2시간 안(RP3) + 한도 넘음(RP6) → 2시간
        ]
        for existing, date, time, quantity, expected in rows:
            with self.subTest(date=date, time=time, quantity=quantity):
                self.fresh(existing)
                result = self.ask(date, time, quantity)  # When
                self.assert_screen(result, expected)  # Then
