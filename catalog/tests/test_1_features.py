"""문제 1 회귀 테스트 — 상품 목록의 지킬 기능 (고치기 전후 모두 통과해야 한다).

맞다고 볼 값은 업무 규칙(docs/rules-1.md)으로 계산한 값이다. 지금 화면 값을 베끼지 않았다.
화면에 보이는 글자(표의 칸)와 저장된 데이터로만 확인하고, 쿼리 모양 · 함수 이름은 보지 않는다.
"""

import re

from django.test import TestCase

from catalog.models import Review, Stock
from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pages import by_name, names, read_rows

DETAIL_RATING = re.compile(r"<h2>리뷰\s*<span[^>]*>(.*?)</span>", re.S)


def list_rows(client, url="/products/"):
    response = client.get(url)
    assert response.status_code == 200, f"{url} 응답 {response.status_code}"
    return read_rows(response.content)


def detail_rating(client, slug):
    html = client.get(f"/products/{slug}/").content.decode("utf-8")
    found = DETAIL_RATING.search(html)
    return " ".join(found.group(1).split()) if found else None


class ProductListFeatureTests(TestCase):
    # 기능: 판매 중인 상품만 목록에 보인다 (R1) · F-CATALOG-001 · T-CATALOG-001-FUNC-001
    # 경우: 판매 중 5개 + 판매 중지 1개 → 5줄만 보이고 판매 중지 상품은 없다
    def test_r1_inactive_hidden(self):
        cake = make_category("케이크", "cake", 1)
        active = [make_product(f"판매 {n}", cake) for n in "ABCDE"]
        make_product("판매 중지", cake, is_active=False)
        rows = list_rows(self.client)
        self.assertEqual(
            sorted(names(rows)), sorted(p.name for p in active),
            f"판매 중 5개 + 판매 중지 1개 → 5줄이어야 하는데 {len(rows)}줄: {names(rows)}",
        )
        self.assertNotIn("판매 중지", names(rows))

    # 기능: 판매 중인 상품만 목록에 보인다 (R1) · F-CATALOG-001 · T-CATALOG-001-FUNC-002
    # 경우: 판매 중지 상품만 1개 → 0줄
    def test_r1_all_inactive_empty(self):
        cake = make_category("케이크", "cake", 1)
        make_product("중지 하나", cake, is_active=False)
        self.assertEqual(list_rows(self.client), [], "판매 중인 상품이 0개면 0줄이어야 한다")

    # 기능: 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다 (R2) · F-CATALOG-002 · T-CATALOG-002-FUNC-001
    # 경우: 케이크(순서 1)와 식빵(순서 2)에 이름순과 다르게 등록한 상품 4개 → 녹차 롤, 호두 롤, 가나 식빵, 우유 식빵 순
    def test_r2_category_order_then_name(self):
        bread = make_category("식빵", "bread", display_order=2)  # 먼저 등록하고 순서는 뒤
        cake = make_category("케이크", "cake", display_order=1)  # 이름은 가나다 뒤지만 순서는 앞
        make_product("호두 롤", cake)
        make_product("우유 식빵", bread)
        make_product("녹차 롤", cake)
        make_product("가나 식빵", bread)  # 이름만으로 정렬하면 맨 앞이 된다
        self.assertEqual(
            names(list_rows(self.client)), ["녹차 롤", "호두 롤", "가나 식빵", "우유 식빵"],
            "케이크(1): 녹차 롤, 호두 롤 → 식빵(2): 가나 식빵, 우유 식빵 순이어야 한다",
        )

    # 기능: 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다 (R3) · F-CATALOG-003 · T-CATALOG-003-FUNC-001
    # 경우: 재료 3개(밀가루 · 버터 · 달걀 순으로 등록) → 「달걀, 밀가루, 버터」 3개 모두 표시
    def test_r3_three_ingredients_all_shown(self):
        cake = make_category("케이크", "cake", 1)
        make_product("셋", cake, ingredients=["밀가루", "버터", "달걀"])  # 가나다순이 아닌 순서로 넣는다
        make_product("넷", cake, ingredients=["설탕", "달걀", "버터", "밀가루"])
        row = by_name(list_rows(self.client))["셋"]
        self.assertEqual(row["ingredients"], "달걀, 밀가루, 버터", "재료 3개는 가나다순으로 모두 보이고 「외」가 붙지 않아야 한다")

    # 기능: 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다 (R3) · F-CATALOG-003 · T-CATALOG-003-FUNC-002
    # 경우: 재료 4개(설탕 · 달걀 · 버터 · 밀가루) → 「달걀, 밀가루, 버터 외 1개」
    def test_r3_four_ingredients_cut(self):
        cake = make_category("케이크", "cake", 1)
        make_product("셋", cake, ingredients=["밀가루", "버터", "달걀"])
        make_product("넷", cake, ingredients=["설탕", "달걀", "버터", "밀가루"])
        row = by_name(list_rows(self.client))["넷"]
        self.assertEqual(row["ingredients"], "달걀, 밀가루, 버터 외 1개", "재료 4개는 가나다순 3개 + 「외 1개」여야 한다")

    # 기능: 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다 (R3) · F-CATALOG-003 · T-CATALOG-003-FUNC-003
    # 경우: 이름순과 다르게 넣은 재료 5개(호두 · 버터 · 밀가루 · 설탕 · 달걀) → 「달걀, 밀가루, 버터 외 2개」 · 다른 상품의 재료 2개(우유 · 소금) → 「소금, 우유」
    def test_r3_five_ingredients_unsorted_input(self):
        cake = make_category("케이크", "cake", 1)
        make_product("다섯", cake, ingredients=["호두", "버터", "밀가루", "설탕", "달걀"])
        make_product("딴 상품", cake, ingredients=["우유", "소금"])
        rows = by_name(list_rows(self.client))
        self.assertEqual(rows["다섯"]["ingredients"], "달걀, 밀가루, 버터 외 2개")
        self.assertEqual(rows["딴 상품"]["ingredients"], "소금, 우유", "다른 상품의 재료가 섞이면 안 된다")

    # 기능: 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다 (R4) · F-CATALOG-004 · T-CATALOG-004-FUNC-001
    # 경우: 영업 매장 재고 0개 → 「품절」 · 재고 1개 → 「1개」 · 재고 기록 없음 → 「품절」
    def test_r4_soldout_boundary(self):
        cake = make_category("케이크", "cake", 1)
        open_store = make_store("본점")
        make_product("재고0", cake, stocks=[(open_store, 0)])
        make_product("재고1", cake, stocks=[(open_store, 1)])
        make_product("재고행없음", cake)
        rows = by_name(list_rows(self.client))
        self.assertEqual(rows["재고0"]["stock"], "품절", "영업 매장 재고 0개 → 「품절」")
        self.assertEqual(rows["재고1"]["stock"], "1개", "영업 매장 재고 1개 → 「1개」")
        self.assertEqual(rows["재고행없음"]["stock"], "품절", "재고 기록이 없으면 합이 0이라 「품절」")

    # 기능: 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다 (R4) · F-CATALOG-004 · T-CATALOG-004-FUNC-002
    # 경우: 영업 매장 3 · 4 + 휴업 매장 10 → 「7개」 · 휴업 매장에만 5 → 「품절」
    def test_r4_open_stores_only(self):
        cake = make_category("케이크", "cake", 1)
        main, gangnam = make_store("본점"), make_store("강남점")
        suwon = make_store("수원점", is_open=False)
        make_product("합산", cake, stocks=[(main, 3), (gangnam, 4), (suwon, 10)], reviews=[5, 4, (1, True)])
        make_product("휴업만", cake, stocks=[(suwon, 5)], reviews=[3])
        rows = by_name(list_rows(self.client))
        self.assertEqual(rows["합산"]["stock"], "7개", "본점 3 + 강남점 4 (+ 휴업 10 제외) → 「7개」")
        self.assertEqual(rows["휴업만"]["stock"], "품절", "휴업 매장에만 5개 → 「품절」")

    # 기능: 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 (R5) · F-CATALOG-005 · T-CATALOG-005-FUNC-001
    # 경우: 보이는 리뷰 4 · 4 · 5 · 4점 + 숨김 1점 → 「4.3 (4)」 · 다른 상품 리뷰 2 · 2점 → 「2.0 (2)」
    def test_r5_hidden_excluded_half_up(self):
        cake = make_category("케이크", "cake", 1)
        make_product("별점", cake, reviews=[4, 4, 5, 4, (1, True)])
        make_product("딴 상품", cake, reviews=[2, 2])
        rows = by_name(list_rows(self.client))
        self.assertEqual(rows["별점"]["rating"], "4.3 (4)", "보이는 리뷰 4·4·5·4 → 평균 4.25 → 「4.3 (4)」(숨김 1점 제외)")
        self.assertEqual(rows["딴 상품"]["rating"], "2.0 (2)", "다른 상품 리뷰가 섞이면 안 된다")

    # 기능: 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 (R5) · F-CATALOG-005 · T-CATALOG-005-FUNC-002
    # 경우: 4점 19개 + 5점 6개(평균 4.24) → 「4.2 (25)」
    def test_r5_round_down_below_half(self):
        cake = make_category("케이크", "cake", 1)
        make_product("내림", cake, reviews=[4] * 19 + [5] * 6)  # 합 106 ÷ 25 = 4.24 → 4.2
        self.assertEqual(by_name(list_rows(self.client))["내림"]["rating"], "4.2 (25)", "평균 4.24 → 「4.2 (25)」")

    # 기능: 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 (R5) · F-CATALOG-005 · T-CATALOG-005-FUNC-003
    # 경우: 리뷰 0개 → 「리뷰 없음」 · 숨김 리뷰만 2개 → 「리뷰 없음」
    def test_r5_no_visible_reviews(self):
        cake = make_category("케이크", "cake", 1)
        make_product("리뷰0", cake)
        make_product("숨김만", cake, reviews=[(1, True), (2, True)])
        rows = by_name(list_rows(self.client))
        self.assertEqual(rows["리뷰0"]["rating"], "리뷰 없음", "리뷰 0개 → 「리뷰 없음」")
        self.assertEqual(rows["숨김만"]["rating"], "리뷰 없음", "보이는 리뷰가 없으면(숨김만 2개) → 「리뷰 없음」")

    # 기능: 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 (R5) · F-CATALOG-005 · T-CATALOG-005-FUNC-004
    # 경우: 리뷰 1개(5점) → 「5.0 (1)」
    def test_r5_single_review(self):
        cake = make_category("케이크", "cake", 1)
        make_product("하나", cake, reviews=[5])
        self.assertEqual(by_name(list_rows(self.client))["하나"]["rating"], "5.0 (1)", "리뷰 1개(5점) → 「5.0 (1)」")

    # 기능: 상품명을 누르면 그 상품의 상세 화면으로 간다 (R6) · F-CATALOG-006 · T-CATALOG-006-FUNC-001
    # 경우: 상품 2개(cake-001 · cake-002) → 이름 링크가 /products/cake-001/ · /products/cake-002/ 이고 열면 200과 상품명이 보인다
    def test_r6_name_links_to_detail(self):
        cake = make_category("케이크", "cake", 1)
        first = make_product("첫째", cake, slug="cake-001")
        second = make_product("둘째", cake, slug="cake-002")
        rows = by_name(list_rows(self.client))
        self.assertEqual(rows["첫째"]["href"], "/products/cake-001/")
        self.assertEqual(rows["둘째"]["href"], "/products/cake-002/")
        for product in (first, second):
            response = self.client.get(rows[product.name]["href"])
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, product.name)

    # 기능: 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다 (R7) · F-CATALOG-007 · T-CATALOG-007-FUNC-001
    # 경우: 재고 본점 3 + 강남점 4 → 「7개」, 본점을 8로 바꾼 뒤 새로 고침 → 「12개」
    def test_r7_stock_change_visible_next_request(self):
        cake = make_category("케이크", "cake", 1)
        main, gangnam = make_store("본점"), make_store("강남점")
        product = make_product("재고 변경", cake, stocks=[(main, 3), (gangnam, 4)])
        self.assertEqual(by_name(list_rows(self.client))["재고 변경"]["stock"], "7개")
        Stock.objects.filter(store=main, product=product).update(quantity=8)
        self.assertEqual(by_name(list_rows(self.client))["재고 변경"]["stock"], "12개", "본점 3 → 8로 바꾼 뒤 새로 고침 → 「12개」(8 + 4)")

    # 기능: 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다 (R7) · F-CATALOG-007 · T-CATALOG-007-FUNC-002
    # 경우: 리뷰 4 · 4점 → 「4.0 (2)」, 5점 추가 → 「4.3 (3)」, 4점 하나 삭제 → 「4.5 (2)」
    def test_r7_review_change_visible_next_request(self):
        cake = make_category("케이크", "cake", 1)
        product = make_product("리뷰 변경", cake, reviews=[4, 4])
        self.assertEqual(by_name(list_rows(self.client))["리뷰 변경"]["rating"], "4.0 (2)")
        Review.objects.create(product=product, rating=5)
        self.assertEqual(by_name(list_rows(self.client))["리뷰 변경"]["rating"], "4.3 (3)", "4·4·5 → 평균 4.33 → 「4.3 (3)」")
        Review.objects.filter(product=product, rating=4).first().delete()
        self.assertEqual(by_name(list_rows(self.client))["리뷰 변경"]["rating"], "4.5 (2)", "4·5 → 평균 4.5 → 「4.5 (2)」")

    # 기능: 상품 상세의 별점도 목록과 같게 보인다 (R8) · F-CATALOG-008 · T-CATALOG-008-FUNC-001
    # 경우: 보이는 리뷰 4 · 4 · 5 · 4점 + 숨김 1점 → 상세 · 목록 모두 「4.3 (4)」 · 숨김만 1개 → 「리뷰 없음」 · 리뷰 1개(5점) → 「5.0 (1)」
    def test_r8_detail_rating_matches_list(self):
        cake = make_category("케이크", "cake", 1)
        data = {
            "별점": (make_product("별점", cake, reviews=[4, 4, 5, 4, (1, True)]), "4.3 (4)"),
            "없음": (make_product("없음", cake, reviews=[(1, True)]), "리뷰 없음"),
            "하나": (make_product("하나", cake, reviews=[5]), "5.0 (1)"),
        }
        rows = by_name(list_rows(self.client))
        for name, (product, expected) in data.items():
            with self.subTest(상품=name):
                self.assertEqual(detail_rating(self.client, product.slug), expected, f"상세의 별점이 규칙 값 「{expected}」여야 한다")
                self.assertEqual(rows[name]["rating"], expected, "목록의 별점도 같아야 한다")

    # 기능: 종류를 고르면 그 종류의 상품만 보인다 (R9) · F-CATALOG-009 · T-CATALOG-009-FUNC-001
    # 경우: 케이크 판매 중 2개 + 판매 중지 1개, 식빵 1개에서 ?category=cake → 녹차 롤 · 호두 롤 2줄만, 필터에 「케이크 (2)」 「식빵 (1)」 · ?category=bread → 우유 식빵
    def test_r9_category_filter_shows_only_selected(self):
        cake = make_category("케이크", "cake", 1)
        bread = make_category("식빵", "bread", 2)
        make_product("호두 롤", cake)
        make_product("녹차 롤", cake)
        make_product("중지 롤", cake, is_active=False)
        make_product("우유 식빵", bread)
        response = self.client.get("/products/?category=cake")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(names(read_rows(response.content)), ["녹차 롤", "호두 롤"], "케이크만, 판매 중인 것만, 가나다순")
        self.assertContains(response, "케이크 (2)")
        self.assertContains(response, "식빵 (1)")
        self.assertEqual(names(list_rows(self.client, "/products/?category=bread")), ["우유 식빵"])

    # 기능: 종류를 고르면 그 종류의 상품만 보인다 (R9) · F-CATALOG-009 · T-CATALOG-009-FUNC-002
    # 경우: 없는 종류 ?category=nothing → 404
    def test_r9_unknown_category_404(self):
        make_category("케이크", "cake", 1)
        self.assertEqual(self.client.get("/products/?category=nothing").status_code, 404)
