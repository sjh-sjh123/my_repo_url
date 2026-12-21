# 문제 2 원인 분석 — 골드 회원 금액이 화면마다 다르다

코드는 고치지 않았다. 담당 서브에이전트가 `analyze-cause` 절차로 분석한 보고를 메인 대화가 옮겨 적었다. 핵심 줄(`catalog/shop_views.py:68-75, 91-95`)은 메인이 코드를 열어 다시 확인했다.
읽은 것: `docs/request-2.md` · `docs/rules-2.md`(P1~P4, 제약 1~4) · `notes/problems.md` 「요청 2」 · `harness/CONTRACT-2.md` 「재현」 · `notes/keep-2.md`(기능 줄은 예시 하나뿐).

## 1. 경로 (요청 주소 → 코드)

| 화면 | 주소 → 뷰/컴포넌트 | 금액을 계산하는 곳 | 설정을 따르나 |
|---|---|---|---|
| 목록 | `/products/` → `catalog/urls.py:9` `views.product_list` → `templates/catalog/product_list.html:22` | 필터 `member_price` (`catalog/templatetags/member.py:14-18`): `settings.MEMBER_DISCOUNT_RATES[tier]` → `price*(100-rate)//100` → 10원 미만 버림 | 예 |
| 상세 | `/products/<slug>/` → `urls.py:10` `shop_views.product_detail` → `product_detail.html:9` | `shop_views.py:16-19` — 같은 식을 뷰 안에 다시 적음 | 예 |
| 장바구니 | `/cart/` → `urls.py:12` `shop_views.cart_view` → `cart.html:13,15,20` | `shop_views.py:68-70` — `Decimal(price*0.9).quantize(Decimal("1E1"), ROUND_HALF_UP)`, 0.9를 직접 적음, **반올림** | **아니오** |
| 주문 | `POST /order/` → `urls.py:15` `shop_views.order_create` → 저장 → `order_complete` → `order_complete.html:12,14,19`(저장된 값을 그림) | `shop_views.py:91-92` — `int(price*0.9)//10*10`, 0.9를 직접 적음, 버림 | **아니오** |
| 배너 | 모든 화면 `templates/base.html:57` → `partials/header_extra.html:11` | 문구 「골드 회원 10% 할인」을 직접 적음 | **아니오** |

값을 더할 수 있는 공용 곳도 열어 봤다. `catalog/context_processors.py:6-13`은 등급 · 라벨 · 장바구니 수만 넘기고 금액은 만들지 않는다. 설정은 `bakery/settings.py:69` `MEMBER_DISCOUNT_RATES = {"basic": 0, "gold": 10}`다. `reservations/`에는 할인 코드가 없다.

## 2. 계산으로 측정값 대조 (정가 4,350원, 골드, 2개, 설정 10%)

| 화면 | 코드를 읽은 계산 | 계산값 | 재현 측정값 | 일치 |
|---|---|---|---|---|
| 목록 | 4,350×90//100 = 3,915 → 10원 미만 버림 | 3,910 | 3,910 | O |
| 상세 | 같은 식(`shop_views.py:17-19`) | 3,910 | 3,910 | O |
| 장바구니 단가 | 4,350×0.9 = 3,915.0 → `quantize(1E1, HALF_UP)`: 391.5를 올려 392 → 3,920 | 3,920 | 3,920 | O |
| 장바구니 합계 | 3,920×2 (`shop_views.py:73-74`) | 7,840 | 7,840 | O |
| 주문 단가 · 금액 | `int(3,915.0)//10*10` = 3,910, ×2 | 3,910 / 7,820 | 7,820 | O |
| 배너 | 문구를 직접 적음 | 「골드 회원 10% 할인」 | 같음 | O |

15%로 덮어쓰면: 목록 · 상세는 설정을 읽어 4,350×85//100 = 3,697 → 3,690이고, 장바구니는 0.9가 그대로 남아 3,920이며, 주문은 3,910, 배너는 「10%」 그대로다. 따라서 3곳(장바구니 · 주문 · 배너)이 따라가지 않아 재현 표의 「설정 반영 2/5」와 같다.

거른 후보: 「뷰가 다른 상품 가격을 읽는다」(같은 `product.price`를 쓴다) · 「세션 · 컨텍스트에서 금액을 더한다」(컨텍스트 프로세서에 금액 코드가 없다).

**원인**: 회원가 계산이 네 곳에 복제돼 있고, 장바구니만 끝자리를 반올림(`ROUND_HALF_UP`)하고 나머지는 버린다. 장바구니 · 주문 · 배너는 0.9와 「10%」를 직접 적어 설정을 따르지 않는다. 규칙 P2(10원 미만 **버림**)와 제약 1 · 2를 어긴다.

## 3. 방법 두 가지 견주기

| 구분 | A. 새 `catalog/pricing.py`로 모음 | B. `catalog/templatetags/member.py` 한 곳으로 (추천) |
|---|---|---|
| 방법 | `pricing.py`에 계산 함수와 할인율 함수를 두고, 뷰 3곳 · 필터 · 컨텍스트 프로세서가 호출한다. 배너는 컨텍스트로 받은 율을 보여 준다 | 이미 설정을 읽는 `member_price`를 뷰 3곳이 불러 쓴다. 할인율 필터를 하나 더해 배너가 쓴다 |
| 바꾸는 파일 | 5개: 신규 `pricing.py` · `shop_views.py` · `member.py` · `context_processors.py`(공용) · `header_extra.html`(공용) | 3개: `shop_views.py` · `member.py` · `header_extra.html`(공용) |
| 화면 값이 바뀔 위험 | 낮음. 공용 파일 2개가 모든 화면에 영향 | 낮음. 단 일반 등급에 함수를 쓰면 안 됨(아래 주의 1) |
| 효과 | 15%에서 5/5, 설정 참조 1곳 | 같음(설정을 읽는 곳을 `member.py` 한 곳으로 줄여야 함) |
| 아쉬운 점 | 파일이 많다 | 뷰가 `templatetags` 모듈을 불러 와 구조상 어색하다 |

값이 틀릴 위험은 같으므로 파일이 적은 **B**를 추천한다. 업무 규칙 · 제약 위반은 둘 다 없다(설정값은 바꾸지 않아 제약 3, 표시 형식은 그대로라 제약 4).

B의 주의:
1. 일반 등급은 `member_price`를 쓰지 말고 지금처럼 정가를 그대로 쓴다(`shop_views.py:72, 94`). 이 함수는 10원 미만을 버리므로 정가 끝자리가 0이 아니면 P1(정가)이 깨진다. seed 정가의 끝자리는 확인하지 못했다(추측).
2. 설정을 읽는 줄은 `member.py`에 한 곳만 둔다(G2). `_rate(tier)` 헬퍼 하나를 두 곳이 쓰게 한다.
3. 배너의 「10%」 글자는 템플릿에서 없앤다. `{{ … }}%` 꼴은 하드코딩 패턴(`harness/problems/p2_member_price.py:42`)에 걸리지 않는다.
4. 고친 뒤 `shop_views.py`의 `Decimal` · `ROUND_HALF_UP` · `settings` import가 안 쓰일 수 있다. 정리는 수정 스킬이 정한다.

## 4. 15%로 바꿀 곳 수

**4곳** = 설정 1곳 + 따르지 않는 3곳.
- `bakery/settings.py:69` — 설정값(운영팀이 바꾼다, 제약 3)
- `catalog/shop_views.py:70` — 장바구니 (0.9)
- `catalog/shop_views.py:92` — 주문 (0.9)
- `templates/partials/header_extra.html:11` — 배너 (「10%」)

`shop_views.py:69`의 「10%」는 주석이라 센 것에서 뺐다. 고친 뒤 목표는 하드코딩 0곳, 설정 참조 1곳이다(`shop_views.py:17`과 `member.py:16`이 지금의 설정 참조 2곳).

## 5. 영향 범위 · 지킬 기능 후보

- 장바구니 단가 · 줄 금액 · 합계, 일반 등급은 정가 (P1 · P2 · P3 · C1 · G1)
- 주문 완료 단가 · 금액과 저장되는 주문 (P1 · P2 · P3 · C1 · G1)
- 상세의 골드 회원가 (P2 · G1 · G2)
- 목록의 골드 회원가 칸 (P2 · G1 · G2) — 문제 1이 지키는 칸과 같은 필터를 쓴다
- 모든 화면 헤더 배너 (P4 · G1)

`notes/keep-2.md`에는 예시 하나(일반 등급 정가)뿐이라, 다음 기능은 체크리스트에 없다: 골드 회원가(P2) · 줄 금액과 합계(P3) · 헤더 배너의 할인율(P4) · 일반 등급 장바구니와 주문의 정가(P1). 테스트로 지켜야 한다. 경계 데이터는 정가 4,350(3,915 → 3,910) · 5,000(4,500) · 2,990(2,691 → 2,690)이다(`docs/rules-2.md` P2).

## 6. 수정 파일 · 건드리지 않을 파일

- 수정 파일: `catalog/shop_views.py` · `catalog/templatetags/member.py` · `templates/partials/header_extra.html`
- 건드리지 않을 파일: `bakery/settings.py` · `catalog/context_processors.py` · `catalog/models.py` · `catalog/views.py` · `templates/catalog/` 템플릿 · `reservations/` · 테스트 · `harness/` · seed · `bakery/diagnostics.py`

## 7. 확인하지 못한 것(추측)

- 담당은 명령(`check.py` · `measure.py` · 서버)을 돌리지 않고 코드를 읽고 손으로 계산했다. `4350*0.9 = 3915.0`이라는 부동소수 값은 가정이며, 재현 측정값과 맞는 것으로 뒷받침된다.
- seed 정가의 끝자리(일반 등급 경계)는 열어 보지 않았다.
- 하드코딩 위치는 `source_report()`의 정규식을 손으로 대 본 것이다.
