"""문제 2 회귀 테스트 — 회원가의 지킬 기능 (고치기 전후 모두 통과해야 한다).

맞다고 볼 값은 업무 규칙(docs/rules-2.md)으로 계산한 값이다. 지금 화면 값을 베끼지 않았다.
화면에 보이는 금액 · 문구로만 확인하고, 함수 이름 · 계산 방식은 보지 않는다. 형식은 CLAUDE.md 「테스트 표준」.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from catalog.tests.pages import read_rows
from catalog.tests.pricing_flow import _text, screen_prices, set_tier


def order_screen(client, items):
    """골드로 (정가, 수량) 목록을 장바구니에 담아 주문하고 주문 완료 화면의 줄 금액들과 주문 금액을 읽는다."""
    set_tier(client, "gold")
    client.post("/cart/clear/")
    for price, quantity in items:
        product = make_product("회원가 상품", make_category(), price=price)
        client.post(f"/cart/add/{product.slug}/", {"quantity": quantity})
    html = client.post("/order/", follow=True).content.decode("utf-8")
    lines = [row["line_total"] for row in read_rows(html.replace("<tr data-line=", "<tr data-product="))]
    return lines, _text(html, "order-total")


class MemberPriceFeatureTests(TestCase):
    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-001
    def test_p1_basic_sees_list_price(self):
        # Given 정답 데이터셋: (등급, 정가, 수량) → 화면마다 보이는 금액
        cases = [
            ("basic", 4350, 2, {"list": "4,350원", "detail": "4,350원", "cart_unit": "4,350원", "order_unit": "4,350원", "banner": ""}),
            ("gold", 4350, 2, {"list": "3,910원", "detail": "3,910원", "order_unit": "3,910원"}),
            ("basic", 2995, 3, {"list": "2,995원", "detail": "2,995원", "cart_unit": "2,995원", "cart_line": "8,985원",
                                "order_unit": "2,995원", "order_total": "8,985원", "banner": ""}),
        ]
        for tier, price, quantity, expected in cases:
            with self.subTest(tier=tier, price=price):
                product = make_product("호두 깜빠뉴", make_category(), price=price)
                # When 그 등급으로 목록 → 상세 → 장바구니 → 주문을 연다
                seen = screen_prices(self.client, product.slug, quantity=quantity, tier=tier)
                # Then 화면에 보이는 금액 · 배너
                self.assertEqual({key: seen[key] for key in expected}, expected)

    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-001
    def test_p2_gold_price_floor_to_10(self):
        # Given 정답 데이터셋: 정가 → 회원가
        for price, expected in [(4350, "3,910원"), (5000, "4,500원")]:
            with self.subTest(price=price):
                product = make_product("깜빠뉴", make_category(), price=price)
                # When 골드로 목록 → 상세 → 주문을 연다
                seen = screen_prices(self.client, product.slug, tier="gold")
                # Then 목록 · 상세 · 주문 단가에 보이는 회원가
                self.assertEqual((seen["list"], seen["detail"], seen["order_unit"]), (expected,) * 3)

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-001
    def test_p3_line_total_and_order_total(self):
        # Given 정답 데이터셋: (정가, 수량) 목록 → 줄 금액들 · 주문 금액
        cases = [([(4350, 2)], ["7,820원"], "7,820원"), ([(4350, 2), (5000, 1)], ["7,820원", "4,500원"], "12,320원")]
        for items, lines, total in cases:
            with self.subTest(items=items):
                # When 골드로 담아 주문한다
                seen_lines, seen_total = order_screen(self.client, items)
                # Then 주문 완료에 보이는 줄 금액 · 주문 금액
                self.assertEqual((sorted(seen_lines), seen_total), (sorted(lines), total))

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-001
    def test_p4_banner_matches_rate(self):
        # Given 정답 데이터셋: 할인율 10%(설정 그대로)인 골드 등급 → 배너 문구
        for rate, expected in [(10, "골드 회원 10% 할인")]:
            with self.subTest(rate=rate):
                product = make_product("깜빠뉴", make_category(), price=4350)
                # When 골드로 화면을 연다
                seen = screen_prices(self.client, product.slug, tier="gold")
                # Then 헤더 배너 문구
                self.assertEqual(seen["banner"], expected)
