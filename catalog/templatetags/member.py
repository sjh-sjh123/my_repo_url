"""상품 목록 표의 회원가 칸에 쓰는 템플릿 필터.

    {% load member %}
    {{ product.price|member_price:member_tier|won }}
"""

from django import template
from django.conf import settings

register = template.Library()


def _rate(tier):
    """회원 등급의 할인율(%). 할인율 설정을 읽는 유일한 곳이다."""
    return settings.MEMBER_DISCOUNT_RATES[tier]


@register.filter
def member_rate(tier):
    """회원 등급의 할인율(%)을 돌려준다(헤더 배너 문구용)."""
    return _rate(tier)


@register.filter
def member_price(price, tier):
    """정가와 회원 등급으로 화면에 보일 회원가(원)를 계산한다."""
    discounted = price * (100 - _rate(tier)) // 100
    return discounted - discounted % 10  # 10원 미만 버림
