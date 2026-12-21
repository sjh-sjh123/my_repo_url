# 문제 1 원인 분석 — 상품 목록이 상품 수만큼 느려진다

코드는 고치지 않았다. 읽은 것: `docs/request-1.md` · `docs/rules-1.md` · `notes/problems.md` · `harness/CONTRACT-1.md` 「문제 기록」과, 아래 코드.

## 1. 요청이 지나가는 길

`/products/` → `catalog/urls.py:9` → `catalog/views.py:27` `product_list` → `templates/catalog/product_list.html` → `catalog/models.py`의 `Product` 속성.

- 뷰(`views.py:29`)는 `Product.objects.filter(is_active=True).order_by(...)` 한 줄이다. `select_related` · `prefetch_related`가 없다.
- 템플릿이 상품(`{% for product in products %}`, 17줄)마다 다음을 읽는다.
  - `product.category.name` (20줄) → 종류를 안 가져왔으므로 쿼리 1번 (`views.py:29`에 `select_related` 없음)
  - `product.ingredient_names` (23줄) → `models.py:54` `self.ingredients.order_by("name")` 쿼리 1번
  - `product.stock_total` (24줄) → `models.py:62` `self.stocks.filter(store__is_open=True).aggregate(...)` 쿼리 1번
  - `product.rating_summary` (27줄에서 2번: 조건 + 출력) → `models.py:68` `self.reviews.filter(...).aggregate(...)` 쿼리 1번씩, 합 2번
- 회원가 칸(22줄)의 `member_price` 필터는 설정값만 계산하고 DB를 읽지 않는다(`catalog/templatetags/member.py:14`).
- 세션은 서명 쿠키(`bakery/settings.py:31`)라 세션 쿼리가 없다. 머리글 · 컨텍스트 프로세서(`context_processors.py`)도 DB를 읽지 않는다.

## 2. 쿼리 수를 코드로 계산해 측정값과 맞춰 본다

상품 1개당 1(종류) + 1(재료) + 1(재고) + 2(별점) = **5개**.
화면 전체에 한 번씩: 상품 목록 1 + 종류 필터 `category_nav()` 1(`views.py:37`) = 2개. 종류를 고른 화면(`?category=`)은 `get_object_or_404(Category)`(`views.py:33`)가 1개 더해 3개.

| 화면 | 상품 수 | 계산 | 계산값 | 측정값(`harness/results/1/measure-repro.json`) |
|---|---|---|---|---|
| 케이크 | 20 | 20×5 + 3 | 103 | 103 |
| 식빵·하드빵 | 120 | 120×5 + 3 | 603 | 603 |
| 전체 | 600 | 600×5 + 2 | 3,002 | 3,002 |

세 화면 모두 계산값과 측정값이 정확히 같다. 그래서 원인으로 본다: **상품마다 쿼리를 다시 던지는 N+1이고, 한 상품 안에서 별점도 두 번 계산한다.**

## 3. 고치는 방법 두 가지

공통 조건: 화면 값은 R1~R7 그대로, 쪽 나누기 없음(제약 1), 결과 저장 없음(제약 2).

| | A. 뷰에서 집계해 붙이기(`annotate`/`Subquery`) | B. 한꺼번에 미리 읽고(`select_related`/`prefetch_related`) 속성은 읽어 온 데이터로 계산 |
|---|---|---|
| 바꾸는 파일 | `catalog/views.py` + `templates/catalog/product_list.html` (속성 이름이 `stock_total` · `rating_summary`와 겹쳐 템플릿을 새 이름으로 바꿔야 함). 재료 3개 줄이기(R3)와 별점 글자 만들기(R5)를 템플릿이나 뷰에 한 번 더 쓰게 된다 | `catalog/views.py` + `catalog/models.py` (템플릿은 그대로) |
| 화면 값 | 재고(`stocks`)와 리뷰(`reviews`)를 한 쿼리에서 함께 합치면 행이 곱해져 합계가 틀린다(재고 합이 리뷰 수만큼 부풀 수 있음). 서브쿼리로 나눠야 해서 R4 · R5 위험이 크다 | 규칙 계산(영업 매장만, 숨김 제외, 가나다순 3개, 반올림 `ROUND_HALF_UP`)을 모델 속성에 그대로 두고 읽는 곳만 바꾼다. 값이 바뀔 여지가 작다 |
| 쿼리 수 | 상품 수와 무관 | 상품 수와 무관: 상품(종류 포함) 1 + 재료 1 + 재고(매장 포함) 1 + 리뷰 1 + 종류 필터 1 (+ 종류 선택 1) = 5~6개 |
| 상세 화면 | 영향 없음 | `rating_summary`가 상세(`product_detail.html:21`)에서도 쓰이므로 같이 지켜야 한다 |

**추천: B.** 바꾸는 파일이 둘(`views.py` · `models.py`)이고 템플릿이 그대로라 화면 값이 바뀔 여지가 가장 작다. A도 파일은 둘이지만 템플릿 · 규칙 계산이 두 곳으로 퍼지고 합계가 틀릴 위험이 있다.

B의 조건(고칠 때 지킬 것):
- 속성은 `self.ingredients.all()` · `self.stocks.all()` · `self.reviews.all()`을 읽고 파이썬에서 걸러 계산한다. 미리 읽지 않은 곳(상품 상세)에서는 그대로 쿼리 1번으로 돌아가 값이 같다.
- 미리 읽기는 요청마다 새로 읽는다. 저장해 두지 않으므로 R7과 제약 2를 지킨다.
- 리뷰는 숨김 리뷰까지 읽어 온다(숨김은 파이썬에서 뺀다). 상품 · 리뷰가 아주 많으면 메모리를 더 쓴다 — 지금 규모(상품 600개)에서는 문제로 보지 않는다(추측, 재서 확인하지 않음).

## 4. 영향 범위

| 바꿀 코드 | 영향을 받는 기능 | 근거 |
|---|---|---|
| `catalog/views.py:product_list` | 상품 목록의 판매 중 상품 · 정렬 · 종류 필터 (R1 · R2), 목록의 재고 · 재료 · 별점 값 | `urls.py:9`, `product_list.html:17-27` |
| `catalog/models.py:Product.ingredient_names` | 목록의 주요 재료 (R3) | 쓰는 곳은 `product_list.html:23`뿐 |
| `catalog/models.py:Product.stock_total` | 목록의 재고 · 품절 (R4) | 쓰는 곳은 `product_list.html:24`뿐 |
| `catalog/models.py:Product.rating_summary` | 목록의 별점 (R5), **상품 상세의 리뷰 머리 별점** | `product_list.html:27`, `product_detail.html:21` |

- 함께 영향받는 화면: 상품 상세(`/products/<slug>/`)의 리뷰 머리 별점. 홈(`views.py:16`)은 `category_nav()`를 쓰지만 이번에 바꾸지 않는다.
- `reservations/` 화면은 이 속성을 쓰지 않는다(`rating_summary` · `stock_total` · `ingredient_names` 검색 결과에 없음).
- `notes/keep-1.md`에 없는 기능: 「상품 상세의 리뷰 머리 별점」과 「종류 필터(`?category=`)」. 테스트로 지켜야 한다.

## 5. 수정 파일 · 건드리지 않을 파일

- 수정 파일: `catalog/views.py` · `catalog/models.py`
- 건드리지 않을 파일: `templates/catalog/product_list.html` · `catalog/shop_views.py` · `catalog/context_processors.py` · `catalog/templatetags/` · `reservations/` · `bakery/` (diagnostics · settings) · seed · 테스트 · 검증 도구

## 6. 확인하지 못한 것(추측)

- 측정에서 쿼리 수는 맞췄지만, 쿼리 1개당 시간을 따로 재지는 않았다. 시간이 쿼리 수에 따라 늘어난다는 것은 측정(60 → 312 → 1,549ms)과 쿼리 수의 비례로 읽은 것이다.
- B를 적용한 뒤 쿼리가 5~6개가 되는지는 고쳐 봐야 안다.
