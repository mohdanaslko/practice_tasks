import pytest


def applyDiscount(price, customerType, couponCode):
    if price < 0:
        raise ValueError('Invalid price')

    discount = 0

    if customerType == 'vip':
        discount = 0.15
    elif customerType == 'regular':
        discount = 0.05

    if couponCode == 'SAVE20':
        discount = max(discount, 0.20)
    elif couponCode == 'SAVE10':
        discount = max(discount, 0.10)

    finalPrice = price * (1 - discount)
    return round(finalPrice * 100) / 100


# ─────────────────────────────────────────────
# Normal Cases
# ─────────────────────────────────────────────

class TestNormalCases:

    def test_vip_no_coupon(self):
        """VIP gets 15% discount, no coupon."""
        assert applyDiscount(100, 'vip', None) == 85.0

    def test_regular_no_coupon(self):
        """Regular customer gets 5% discount, no coupon."""
        assert applyDiscount(100, 'regular', None) == 95.0

    def test_guest_no_coupon(self):
        """Unknown customer type gets 0% discount."""
        assert applyDiscount(100, 'guest', None) == 100.0

    def test_vip_with_save10(self):
        """VIP (15%) + SAVE10 (10%) → VIP wins at 15%."""
        assert applyDiscount(100, 'vip', 'SAVE10') == 85.0

    def test_vip_with_save20(self):
        """VIP (15%) + SAVE20 (20%) → SAVE20 wins at 20%."""
        assert applyDiscount(100, 'vip', 'SAVE20') == 80.0

    def test_regular_with_save10(self):
        """Regular (5%) + SAVE10 (10%) → SAVE10 wins at 10%."""
        assert applyDiscount(100, 'regular', 'SAVE10') == 90.0

    def test_regular_with_save20(self):
        """Regular (5%) + SAVE20 (20%) → SAVE20 wins at 20%."""
        assert applyDiscount(100, 'regular', 'SAVE20') == 80.0

    def test_guest_with_save20(self):
        """No customer discount + SAVE20 → SAVE20 applies at 20%."""
        assert applyDiscount(100, 'guest', 'SAVE20') == 80.0

    def test_guest_with_save10(self):
        """No customer discount + SAVE10 → SAVE10 applies at 10%."""
        assert applyDiscount(100, 'guest', 'SAVE10') == 90.0

    def test_decimal_price(self):
        """Decimal price is handled and result is rounded to 2dp."""
        assert applyDiscount(99.99, 'vip', None) == 84.99

    def test_large_price(self):
        """Large price value works correctly."""
        assert applyDiscount(10000, 'vip', 'SAVE20') == 8000.0

    def test_rounding_precision(self):
        """Result is rounded to 2 decimal places."""
        result = applyDiscount(33.33, 'regular', None)
        assert result == round(33.33 * 0.95 * 100) / 100


# ─────────────────────────────────────────────
# Edge Cases
# ─────────────────────────────────────────────

class TestEdgeCases:

    def test_price_zero(self):
        """Zero price always returns 0 regardless of discounts."""
        assert applyDiscount(0, 'vip', 'SAVE20') == 0.0

    def test_price_very_small(self):
        """Very small price (e.g. 0.01) rounds correctly."""
        assert applyDiscount(0.01, 'vip', None) == round(0.01 * 0.85 * 100) / 100

    def test_unknown_coupon_code(self):
        """Unrecognised coupon code applies no coupon discount."""
        assert applyDiscount(100, 'vip', 'INVALIDCODE') == 85.0

    def test_none_coupon_code(self):
        """None as coupon code applies no coupon discount."""
        assert applyDiscount(100, 'regular', None) == 95.0

    def test_empty_string_coupon(self):
        """Empty string coupon applies no coupon discount."""
        assert applyDiscount(100, 'vip', '') == 85.0

    def test_empty_string_customer_type(self):
        """Empty string customer type gets no customer discount."""
        assert applyDiscount(100, '', 'SAVE20') == 80.0

    def test_none_customer_type(self):
        """None customer type gets no customer discount."""
        assert applyDiscount(100, None, 'SAVE10') == 90.0

    def test_case_sensitive_customer_type(self):
        """Customer type matching is case-sensitive — 'VIP' != 'vip'."""
        assert applyDiscount(100, 'VIP', None) == 100.0

    def test_case_sensitive_coupon_code(self):
        """Coupon code matching is case-sensitive — 'save20' != 'SAVE20'."""
        assert applyDiscount(100, 'guest', 'save20') == 100.0

    def test_save10_does_not_override_higher_vip_discount(self):
        """SAVE10 (10%) should NOT override VIP discount (15%)."""
        assert applyDiscount(200, 'vip', 'SAVE10') == 170.0

    def test_save20_overrides_vip_discount(self):
        """SAVE20 (20%) should override VIP discount (15%)."""
        assert applyDiscount(200, 'vip', 'SAVE20') == 160.0

    def test_price_exactly_one_cent(self):
        """Price of 0.01 with no discount returns 0.01."""
        assert applyDiscount(0.01, 'guest', None) == 0.01


# ─────────────────────────────────────────────
# Error Cases
# ─────────────────────────────────────────────

class TestErrorCases:

    def test_negative_price_raises_value_error(self):
        """Negative price must raise ValueError."""
        with pytest.raises(ValueError, match='Invalid price'):
            applyDiscount(-1, 'vip', None)

    def test_negative_price_with_coupon_raises_value_error(self):
        """Negative price with coupon still raises ValueError."""
        with pytest.raises(ValueError, match='Invalid price'):
            applyDiscount(-50, 'regular', 'SAVE20')

    def test_negative_price_large_raises_value_error(self):
        """Large negative price raises ValueError."""
        with pytest.raises(ValueError, match='Invalid price'):
            applyDiscount(-9999, 'guest', 'SAVE10')

    def test_string_price_raises_type_error(self):
        """String price should raise TypeError during arithmetic."""
        with pytest.raises(TypeError):
            applyDiscount('100', 'vip', None)

    def test_none_price_raises_type_error(self):
        """None price should raise TypeError during comparison."""
        with pytest.raises(TypeError):
            applyDiscount(None, 'vip', None)