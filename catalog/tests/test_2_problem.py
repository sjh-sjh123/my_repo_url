"""문제 2 재현 테스트 — 골드 회원 금액이 화면마다 다르다 (고치기 전에는 실패가 정상, 고친 뒤 통과).

맞다고 볼 값은 업무 규칙(docs/rules-2.md)으로 계산한 값이다. 지금 화면 값을 베끼지 않았다. 형식은 CLAUDE.md 「테스트 표준」.
"""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices
from harness.problems.p2_member_price import describe_follow, follow_report, source_report


class MemberPriceProblemTests(TestCase):
    def walnut_campagne(self):
        return make_product("호두 깜빠뉴", make_category(), price=4350, slug="walnut-campagne")

    # 기능: 장바구니 단가도 상세 화면의 회원가와 같다 (C1) · F-PRICING-005 · T-PRICING-005-REG-001
    def test_c1_cart_unit_matches_detail(self):
        # Given 골드 회원, 호두 깜빠뉴(정가 4,350원) 2개
        product = self.walnut_campagne()
        # When 상세 → 장바구니 → 주문을 연다
        seen = screen_prices(self.client, product.slug, quantity=2, tier="gold")
        # Then 장바구니 단가 = 상세 회원가, 장바구니 합계 = 주문 금액
        self.assertEqual(
            (seen["cart_unit"], seen["cart_total"]), (seen["detail"], seen["order_total"]),
            f"상세 {seen['detail']} · 주문 {seen['order_total']} ↔ 장바구니 단가 {seen['cart_unit']} · 합계 {seen['cart_total']}",
        )

    # 기능: 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 (G1) · F-PRICING-006 · T-PRICING-006-REG-001
    def test_g1_screens_follow_setting(self):
        # Given 골드 회원, 호두 깜빠뉴 2개, 할인율 15%로 덮어쓴 설정
        product = self.walnut_campagne()
        with override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 15}):
            # When 다섯 화면을 연다
            report = follow_report(screen_prices(self.client, product.slug, quantity=2, tier="gold"))
        # Then 목록 · 상세 · 장바구니 · 주문 · 배너가 모두 15% 값(3,690원 · 「골드 회원 15% 할인」)을 보인다
        self.assertTrue(all(ok for ok, _ in report.values()), describe_follow(report))

    # 기능: 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 (G2) · F-PRICING-007 · T-PRICING-007-REG-001
    def test_g2_rate_read_once_no_literals(self):
        # Given 화면 코드(뷰 · 템플릿)
        # When 설정 참조와 하드코딩 위치를 찾는다
        found = source_report()
        # Then 설정 참조 1곳, 하드코딩 0곳
        self.assertEqual((len(found["setting_reads"]), found["literals"]), (1, []), f"설정 참조 {found['setting_reads']}")
