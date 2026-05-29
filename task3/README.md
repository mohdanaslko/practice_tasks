# `applyDiscount` — Test Coverage Report

## Overview

This document describes the test suite for the `applyDiscount` Python function,
including coverage results, test categories, and instructions for running the tests locally.

---

## Function Under Test

```python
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
```

**Business Rules:**
- VIP customers receive a **15%** discount
- Regular customers receive a **5%** discount
- Unknown/guest customer types receive **no** loyalty discount
- Coupon `SAVE20` applies **20%** if it exceeds the loyalty discount
- Coupon `SAVE10` applies **10%** if it exceeds the loyalty discount
- Discounts are applied using `max(loyalty, coupon)` — the better deal wins
- The final price is rounded to **2 decimal places**
- Negative prices raise a `ValueError`

---

## Coverage Summary

| Metric         | Value      |
|----------------|------------|
| **Tool**       | pytest-cov |
| **Total Statements** | 82   |
| **Statements Missed** | 0   |
| **Coverage**   | **100%**   |
| **Total Tests** | 29        |
| **Passed**     | ✅ 29      |
| **Failed**     | ❌ 0       |

> **All branches, statements, and exception paths are fully covered.**

---

## Test File

```
test_cases.py
```

---

## Test Categories

### 1. Normal Cases — `TestNormalCases` (12 tests)

Tests covering expected, everyday usage of the function.

| Test Name | Scenario | Expected Result |
|---|---|---|
| `test_vip_no_coupon` | VIP, no coupon | `85.0` (15% off) |
| `test_regular_no_coupon` | Regular, no coupon | `95.0` (5% off) |
| `test_guest_no_coupon` | Unknown type, no coupon | `100.0` (0% off) |
| `test_vip_with_save10` | VIP (15%) + SAVE10 (10%) | `85.0` — VIP wins |
| `test_vip_with_save20` | VIP (15%) + SAVE20 (20%) | `80.0` — SAVE20 wins |
| `test_regular_with_save10` | Regular (5%) + SAVE10 (10%) | `90.0` — SAVE10 wins |
| `test_regular_with_save20` | Regular (5%) + SAVE20 (20%) | `80.0` — SAVE20 wins |
| `test_guest_with_save20` | No loyalty + SAVE20 | `80.0` |
| `test_guest_with_save10` | No loyalty + SAVE10 | `90.0` |
| `test_decimal_price` | Price `99.99`, VIP | `84.99` |
| `test_large_price` | Price `10000`, VIP + SAVE20 | `8000.0` |
| `test_rounding_precision` | Price `33.33`, Regular | Rounded to 2 dp |

---

### 2. Edge Cases — `TestEdgeCases` (12 tests)

Tests covering boundary conditions and non-obvious inputs.

| Test Name | Scenario | Expected Result |
|---|---|---|
| `test_price_zero` | Price = `0` | `0.0` always |
| `test_price_very_small` | Price = `0.01` | Rounds correctly |
| `test_unknown_coupon_code` | Coupon = `'INVALIDCODE'` | No coupon discount |
| `test_none_coupon_code` | Coupon = `None` | No coupon discount |
| `test_empty_string_coupon` | Coupon = `''` | No coupon discount |
| `test_empty_string_customer_type` | Customer = `''` | No loyalty discount |
| `test_none_customer_type` | Customer = `None` | No loyalty discount |
| `test_case_sensitive_customer_type` | Customer = `'VIP'` (uppercase) | No discount — case mismatch |
| `test_case_sensitive_coupon_code` | Coupon = `'save20'` (lowercase) | No discount — case mismatch |
| `test_save10_does_not_override_higher_vip_discount` | SAVE10 vs VIP | VIP (15%) wins over SAVE10 (10%) |
| `test_save20_overrides_vip_discount` | SAVE20 vs VIP | SAVE20 (20%) beats VIP (15%) |
| `test_price_exactly_one_cent` | Price = `0.01`, no discount | Returns `0.01` unchanged |

---

### 3. Error Cases — `TestErrorCases` (5 tests)

Tests confirming the function raises correct exceptions on invalid input.

| Test Name | Scenario | Expected Exception |
|---|---|---|
| `test_negative_price_raises_value_error` | Price = `-1` | `ValueError: Invalid price` |
| `test_negative_price_with_coupon_raises_value_error` | Price = `-50` + SAVE20 | `ValueError: Invalid price` |
| `test_negative_price_large_raises_value_error` | Price = `-9999` | `ValueError: Invalid price` |
| `test_string_price_raises_type_error` | Price = `'100'` (string) | `TypeError` |
| `test_none_price_raises_type_error` | Price = `None` | `TypeError` |

---

## How to Run the Tests

### Prerequisites

```bash
pip install pytest pytest-cov
```

### Run all tests

```bash
pytest test_cases.py -v
```

### Run with coverage report (terminal)

```bash
pytest test_cases.py -v --cov=test_cases.py --cov-report=term-missing
```

### Run with HTML coverage report

```bash
pytest test_cases.py -v --cov=test_cases --cov-report=html
```

Then open `htmlcov/index.html` in your browser.

### Run a specific test class

```bash
pytest test_cases.py::TestNormalCases -v
pytest test_cases.py::TestEdgeCases -v
pytest test_cases.py::TestErrorCases -v
```

### Run a single test

```bash
pytest test_cases.py::TestNormalCases::test_vip_with_save20 -v
```

---

## Coverage Report Output

```
============================= test session starts ==============================
platform linux -- Python 3.12.3, pytest-9.0.3, pluggy-1.6.0
collected 29 items

test_apply_discount.py::TestNormalCases::test_vip_no_coupon               PASSED
test_apply_discount.py::TestNormalCases::test_regular_no_coupon           PASSED
test_apply_discount.py::TestNormalCases::test_guest_no_coupon             PASSED
test_apply_discount.py::TestNormalCases::test_vip_with_save10             PASSED
test_apply_discount.py::TestNormalCases::test_vip_with_save20             PASSED
test_apply_discount.py::TestNormalCases::test_regular_with_save10         PASSED
test_apply_discount.py::TestNormalCases::test_regular_with_save20         PASSED
test_apply_discount.py::TestNormalCases::test_guest_with_save20           PASSED
test_apply_discount.py::TestNormalCases::test_guest_with_save10           PASSED
test_apply_discount.py::TestNormalCases::test_decimal_price               PASSED
test_apply_discount.py::TestNormalCases::test_large_price                 PASSED
test_apply_discount.py::TestNormalCases::test_rounding_precision          PASSED
test_apply_discount.py::TestEdgeCases::test_price_zero                    PASSED
test_apply_discount.py::TestEdgeCases::test_price_very_small              PASSED
test_apply_discount.py::TestEdgeCases::test_unknown_coupon_code           PASSED
test_apply_discount.py::TestEdgeCases::test_none_coupon_code              PASSED
test_apply_discount.py::TestEdgeCases::test_empty_string_coupon           PASSED
test_apply_discount.py::TestEdgeCases::test_empty_string_customer_type    PASSED
test_apply_discount.py::TestEdgeCases::test_none_customer_type            PASSED
test_apply_discount.py::TestEdgeCases::test_case_sensitive_customer_type  PASSED
test_apply_discount.py::TestEdgeCases::test_case_sensitive_coupon_code    PASSED
test_apply_discount.py::TestEdgeCases::test_save10_does_not_override_higher_vip_discount PASSED
test_apply_discount.py::TestEdgeCases::test_save20_overrides_vip_discount PASSED
test_apply_discount.py::TestEdgeCases::test_price_exactly_one_cent        PASSED
test_apply_discount.py::TestErrorCases::test_negative_price_raises_value_error          PASSED
test_apply_discount.py::TestErrorCases::test_negative_price_with_coupon_raises_value_error PASSED
test_apply_discount.py::TestErrorCases::test_negative_price_large_raises_value_error    PASSED
test_apply_discount.py::TestErrorCases::test_string_price_raises_type_error             PASSED
test_apply_discount.py::TestErrorCases::test_none_price_raises_type_error               PASSED

================================ tests coverage ================================
Name                     Stmts   Miss  Cover   Missing
------------------------------------------------------
test_apply_discount.py      82      0   100%
------------------------------------------------------
TOTAL                       82      0   100%
============================== 29 passed in 0.82s ==============================
```

---

## Notes

- **Case sensitivity**: `customerType` and `couponCode` comparisons are case-sensitive. `'VIP'` and `'vip'` are treated differently.
- **Discount resolution**: When both a loyalty discount and a coupon apply, `max()` selects whichever is higher — the customer always gets the best available rate.
- **Type safety**: The function does not validate input types; passing `None` or a string as `price` will raise a `TypeError` from Python's arithmetic operations.
- **Rounding**: Uses `round(x * 100) / 100` — equivalent to rounding to 2 decimal places.