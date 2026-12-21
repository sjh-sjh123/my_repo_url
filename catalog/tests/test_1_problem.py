"""문제 1 재현 테스트 — 목록을 여는 쿼리 수가 상품 수와 무관해야 한다 (고치기 전에는 실패가 정상)."""

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from catalog.tests.factories import make_category, make_products, make_store

LIMIT = 8


def queries_for_list(client):
    with CaptureQueriesContext(connection) as captured:
        response = client.get("/products/")
    assert response.status_code == 200
    return len(captured.captured_queries), response.content.count(b"data-product=")


class ProductListQueryTests(TestCase):
    # 기능: 목록을 여는 쿼리 수가 상품 수와 무관하다 (G1) · F-CATALOG-010 · T-CATALOG-010-REG-001
    # 경우: 상품 5개 → 25개로 늘림 → 목록 5줄 · 25줄, 쿼리 수가 같고 8개 이하
    def test_g1_queries_independent_of_product_count(self):
        category = make_category("대량", "bulk", display_order=99)
        stores = [make_store(), make_store(), make_store(is_open=False)]
        make_products(5, category=category, stores=stores)
        small_queries, small_rows = queries_for_list(self.client)
        make_products(20, category=category, stores=stores)
        large_queries, large_rows = queries_for_list(self.client)
        self.assertEqual((small_rows, large_rows), (5, 25), "목록 줄 수가 5줄, 25줄이어야 한다")
        self.assertEqual(
            small_queries, large_queries,
            f"상품 {small_rows}개 → 쿼리 {small_queries}개, 상품 {large_rows}개 → 쿼리 {large_queries}개"
            f"({large_queries - small_queries}개 증가). 증가 0개여야 한다",
        )
        self.assertLessEqual(large_queries, LIMIT, f"상품 {large_rows}개 → 쿼리 {large_queries}개. {LIMIT}개 이하여야 한다")
