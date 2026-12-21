# 기능 · 코드 · 테스트 매핑

파일을 고쳤을 때 영향 범위의 테스트만 먼저 골라 돌리려고, 기능 ↔ 코드 ↔ 테스트를 이은 표다. 선별 · 유지 규칙은 CLAUDE.md 「공통 규칙」, ID 형식은 「이름 규칙」을 따른다.

- 쓰는 법: 바뀐 파일(`git status`, 새 파일 포함)의 경로로 「코드」 칸을 찾는다. 걸린 행의 테스트만 먼저 돌린다(`manage.py test <라벨>`). 파일이 표에 없거나 「공용」이면 전부 돌리고, 끝에는 늘 `check.py all`을 돌린다.
- 테스트 칸 꼴(구축 · 수정 기준): `T-… → 테스트 함수 이름 (경우 → 정답)`. 항목은 `<br>`로 나눈다. 괄호의 「경우 → 정답」은 그 테스트 위 주석의 `# 경우:` 줄과 글자가 같아야 하고, 내용은 `notes/keep-N.md`의 정답 데이터셋과 테스트 본문에서 옮긴다(지어내지 않는다). 한 테스트가 여러 경우를 보면 ` · `로 잇는다. 비어 있으면 아직 테스트를 만들기 전의 기능이다(ID 검사가 건너뛴다).
- 테스트를 더하거나 고칠 때는 테스트 주석(`# 기능:` · `# 경우:`)과 이 칸을 함께 고친다. 어긋나면 ID 검사(`catalog/tests/ids.py` · `test_N_ids.py`)가 잡는다.
- 라벨: 문제 1의 지킬 기능(R1~R9)은 `catalog.tests.test_1_features`, 재현(G1)은 `catalog.tests.test_1_problem`, 화면 열림(공통)은 `catalog.tests.test_smoke`. 한 테스트만 돌릴 때는 뒤에 `.클래스.테스트이름`을 붙인다.
- 문제 2 · 3 기능은 담당 서브에이전트가 직접 쓰지 않는다. 두 담당의 보고를 받아 메인 대화가 한 번에 적는다.
- 「공용」 = 모든 화면(또는 여러 앱)이 실행하는 코드다. 아래 「공용 코드」 절에 모았다.

## 기능 매핑

| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름) | 검증 기준 번호 |
|---|---|---|---|---|
| F-CATALOG-001 | 판매 중인 상품만 목록에 보인다 | `catalog/views.py:product_list` | T-CATALOG-001-FUNC-001 → test_r1_inactive_hidden (판매 중 5개 + 판매 중지 1개 → 5줄만 보이고 판매 중지 상품은 없다)<br>T-CATALOG-001-FUNC-002 → test_r1_all_inactive_empty (판매 중지 상품만 1개 → 0줄) | R1 |
| F-CATALOG-002 | 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다 | `catalog/views.py:product_list` | T-CATALOG-002-FUNC-001 → test_r2_category_order_then_name (케이크(순서 1)와 식빵(순서 2)에 이름순과 다르게 등록한 상품 4개 → 녹차 롤, 호두 롤, 가나 식빵, 우유 식빵 순) | R2 |
| F-CATALOG-003 | 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다 | `catalog/models.py:Product.ingredient_names` (공용) | T-CATALOG-003-FUNC-001 → test_r3_three_ingredients_all_shown (재료 3개(밀가루 · 버터 · 달걀 순으로 등록) → 「달걀, 밀가루, 버터」 3개 모두 표시)<br>T-CATALOG-003-FUNC-002 → test_r3_four_ingredients_cut (재료 4개(설탕 · 달걀 · 버터 · 밀가루) → 「달걀, 밀가루, 버터 외 1개」)<br>T-CATALOG-003-FUNC-003 → test_r3_five_ingredients_unsorted_input (이름순과 다르게 넣은 재료 5개(호두 · 버터 · 밀가루 · 설탕 · 달걀) → 「달걀, 밀가루, 버터 외 2개」 · 다른 상품의 재료 2개(우유 · 소금) → 「소금, 우유」) | R3 |
| F-CATALOG-004 | 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다 | `catalog/models.py:Product.stock_total` (공용) | T-CATALOG-004-FUNC-001 → test_r4_soldout_boundary (영업 매장 재고 0개 → 「품절」 · 재고 1개 → 「1개」 · 재고 기록 없음 → 「품절」)<br>T-CATALOG-004-FUNC-002 → test_r4_open_stores_only (영업 매장 3 · 4 + 휴업 매장 10 → 「7개」 · 휴업 매장에만 5 → 「품절」) | R4 |
| F-CATALOG-005 | 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 | `catalog/models.py:Product.rating_summary` (공용) | T-CATALOG-005-FUNC-001 → test_r5_hidden_excluded_half_up (보이는 리뷰 4 · 4 · 5 · 4점 + 숨김 1점 → 「4.3 (4)」 · 다른 상품 리뷰 2 · 2점 → 「2.0 (2)」)<br>T-CATALOG-005-FUNC-002 → test_r5_round_down_below_half (4점 19개 + 5점 6개(평균 4.24) → 「4.2 (25)」)<br>T-CATALOG-005-FUNC-003 → test_r5_no_visible_reviews (리뷰 0개 → 「리뷰 없음」 · 숨김 리뷰만 2개 → 「리뷰 없음」)<br>T-CATALOG-005-FUNC-004 → test_r5_single_review (리뷰 1개(5점) → 「5.0 (1)」) | R5 |
| F-CATALOG-006 | 상품명을 누르면 그 상품의 상세 화면으로 간다 | `templates/catalog/product_list.html:19` · `catalog/urls.py:product_detail 경로` | T-CATALOG-006-FUNC-001 → test_r6_name_links_to_detail (상품 2개(cake-001 · cake-002) → 이름 링크가 /products/cake-001/ · /products/cake-002/ 이고 열면 200과 상품명이 보인다) | R6 |
| F-CATALOG-007 | 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다 | `catalog/views.py:product_list` | T-CATALOG-007-FUNC-001 → test_r7_stock_change_visible_next_request (재고 본점 3 + 강남점 4 → 「7개」, 본점을 8로 바꾼 뒤 새로 고침 → 「12개」)<br>T-CATALOG-007-FUNC-002 → test_r7_review_change_visible_next_request (리뷰 4 · 4점 → 「4.0 (2)」, 5점 추가 → 「4.3 (3)」, 4점 하나 삭제 → 「4.5 (2)」) | R7 |
| F-CATALOG-008 | 상품 상세의 별점도 목록과 같게 보인다 | `catalog/models.py:Product.rating_summary` (공용) · `catalog/shop_views.py:product_detail` · `templates/catalog/product_detail.html:21` | T-CATALOG-008-FUNC-001 → test_r8_detail_rating_matches_list (보이는 리뷰 4 · 4 · 5 · 4점 + 숨김 1점 → 상세 · 목록 모두 「4.3 (4)」 · 숨김만 1개 → 「리뷰 없음」 · 리뷰 1개(5점) → 「5.0 (1)」) | R8 |
| F-CATALOG-009 | 종류를 고르면 그 종류의 상품만 보인다 | `catalog/views.py:product_list` · `catalog/views.py:category_nav` | T-CATALOG-009-FUNC-001 → test_r9_category_filter_shows_only_selected (케이크 판매 중 2개 + 판매 중지 1개, 식빵 1개에서 ?category=cake → 녹차 롤 · 호두 롤 2줄만, 필터에 「케이크 (2)」 「식빵 (1)」 · ?category=bread → 우유 식빵)<br>T-CATALOG-009-FUNC-002 → test_r9_unknown_category_404 (없는 종류 ?category=nothing → 404) | R9 |
| F-CATALOG-010 | 목록을 여는 쿼리 수가 상품 수와 무관하다 | `catalog/views.py:product_list` · `catalog/models.py:Product.ingredient_names · stock_total · rating_summary` (공용) · `templates/catalog/product_list.html` | T-CATALOG-010-REG-001 → test_g1_queries_independent_of_product_count (상품 5개 → 25개로 늘림 → 목록 5줄 · 25줄, 쿼리 수가 같고 8개 이하) | G1 |
| F-COMMON-001 | 주요 화면(홈 · 목록 · 종류 필터 · 상품 상세)이 열린다 | `catalog/urls.py` · `bakery/urls.py` (공용) | T-COMMON-001-FUNC-001 → test_pages_open (홈 · 상품 목록 · ?category=cake · 상품 상세를 연다 → 모두 200) | 공통 |
| F-PRICING-001 | 일반 등급에는 모든 화면에서 정가가 보인다 | `catalog/shop_views.py:cart_view` · `catalog/shop_views.py:order_create` · `catalog/shop_views.py:product_detail` · `catalog/templatetags/member.py:member_price` | T-PRICING-001-FUNC-001 → test_p1_basic_sees_list_price | P1 |
| F-PRICING-002 | 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 | `catalog/shop_views.py:product_detail` · `catalog/shop_views.py:cart_view` · `catalog/shop_views.py:order_create` · `catalog/templatetags/member.py:member_price` · `templates/catalog/product_list.html:22` | T-PRICING-002-FUNC-001 → test_p2_gold_price_floor_to_10 | P2 |
| F-PRICING-003 | 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 | `catalog/shop_views.py:cart_view` · `catalog/shop_views.py:order_create` · `templates/catalog/cart.html:13-20` · `templates/catalog/order_complete.html:12-19` | T-PRICING-003-FUNC-001 → test_p3_line_total_and_order_total | P3 |
| F-PRICING-004 | 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 | `templates/partials/header_extra.html:11` (공용) · `catalog/templatetags/member.py` 할인율 필터(신설 예정) · `catalog/context_processors.py:member` (공용, 등급만 넘김) | T-PRICING-004-FUNC-001 → test_p4_banner_matches_rate | P4 |
| F-PRICING-005 | 장바구니 단가도 상세 화면의 회원가와 같다 | `catalog/shop_views.py:cart_view` · `catalog/shop_views.py:order_create` · `catalog/shop_views.py:product_detail` | T-PRICING-005-REG-001 → test_c1_cart_unit_matches_detail | C1 |
| F-PRICING-006 | 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 | `catalog/shop_views.py:product_detail` · `catalog/shop_views.py:cart_view` · `catalog/shop_views.py:order_create` · `catalog/templatetags/member.py:member_price` · `templates/partials/header_extra.html:11` (공용) | T-PRICING-006-REG-001 → test_g1_screens_follow_setting | G1 |
| F-PRICING-007 | 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 | `catalog/shop_views.py` · `catalog/templatetags/member.py` · `templates/partials/header_extra.html` (공용) · `bakery/settings.py:69` (공용) | T-PRICING-007-REG-001 → test_g2_rate_read_once_no_literals | G2 |
| F-PICKUP-001 | 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 | `reservations/views.py:reservation_new` (저장 77~84줄) | T-PICKUP-001-FUNC-001 → test_ok_accepted_saves_reservation_and_notification | OK |
| F-PICKUP-002 | 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 | `reservations/views.py:reservation_new` (54~59줄) | T-PICKUP-002-FUNC-001 → test_rp2_pickup_time_within_opening_hours | RP2 |
| F-PICKUP-003 | 픽업은 지금부터 2시간 뒤부터 받는다 | `reservations/views.py:reservation_new` (60~61줄) | T-PICKUP-003-FUNC-001 → test_rp3_pickup_two_hours_ahead | RP3 |
| F-PICKUP-004 | 픽업 날짜는 오늘부터 7일 이내만 받는다 | `reservations/views.py:reservation_new` (49~50줄) | T-PICKUP-004-FUNC-001 → test_rp4_pickup_date_within_seven_days | RP4 |
| F-PICKUP-005 | 한 번에 1~10개만 받는다 | `reservations/views.py:reservation_new` (47~48줄) | T-PICKUP-005-FUNC-001 → test_rp5_quantity_one_to_ten | RP5 |
| F-PICKUP-006 | 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 | `reservations/views.py:reservation_new` (63~70줄) · `reservations/models.py:DailyCapacity` | T-PICKUP-006-FUNC-001 → test_rp6_daily_limit_declines_with_remaining | RP6 |
| F-PICKUP-007 | 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 | `reservations/views.py:reservation_new` (47~70줄의 `elif` 순서) | T-PICKUP-007-FUNC-001 → test_prio_highest_priority_message_only | PRIO |
| F-PICKUP-008 | 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 | `reservations/views.py:reservation_new` (51~52줄) · `reservations/models.py:PickupSetting.closed_weekday` | T-PICKUP-008-REG-001 → test_c1_closed_weekday_declined_other_days_accepted | C1 |
| F-PICKUP-009 | 하루 한도는 시각이 달라도 그날 합계로 센다 | `reservations/views.py:reservation_new` (63~70줄) · `reservations/models.py:DailyCapacity` | T-PICKUP-009-REG-001 → test_c2_daily_limit_counts_whole_day | C2 |

## 공용 코드

이 파일 가운데 하나라도 바뀌면 선별하지 않고 전부 돌린다.

| 파일 | 왜 공용인가 |
|---|---|
| `catalog/models.py` | 픽업 예약 앱도 `Product` · `Store`를 불러 쓴다(`reservations/models.py:5` · `reservations/views.py:10`) |
| `catalog/context_processors.py` | 모든 화면에 회원 등급 · 장바구니 수를 넘긴다(`bakery/settings.py`의 context_processors) |
| `templates/base.html` | 모든 화면 템플릿이 확장한다 |
| `templates/partials/header_extra.html` · `templates/partials/nav_extra.html` | `base.html`이 포함한다 |
| `bakery/settings.py` · `bakery/urls.py` | 앱 전체의 설정과 주소 |
| `bakery/diagnostics.py` | 모든 요청이 지나가는 미들웨어(디버그 바) |
