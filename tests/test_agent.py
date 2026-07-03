# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import pytest
from app.agent import redeem_discount_code, DISCOUNT_CODES


@pytest.fixture(autouse=True)
def reset_discount_codes():
    """Fixture to reset the in-memory DISCOUNT_CODES state before each test."""
    DISCOUNT_CODES.clear()
    DISCOUNT_CODES.update(
        {
            "WELCOME50": {"redeemed": False, "discount": "50%", "active": True},
            "SUMMER20": {"redeemed": False, "discount": "20%", "active": True},
        }
    )
    yield


def test_redeem_discount_success():
    """Verify that a registered user can successfully redeem a valid, active discount code."""
    res = redeem_discount_code("user_1", "WELCOME50")
    assert "Success" in res
    assert "successfully redeemed" in res
    assert DISCOUNT_CODES["WELCOME50"]["redeemed"] is True


def test_redeem_discount_unregistered_user():
    """Verify that identity verification gates block unregistered user IDs from redeeming codes."""
    res = redeem_discount_code("unregistered_user", "WELCOME50")
    assert "Error" in res
    assert "is not registered" in res
    assert DISCOUNT_CODES["WELCOME50"]["redeemed"] is False


def test_redeem_discount_invalid_code():
    """Verify that database integrity checks reject non-existent discount codes."""
    res = redeem_discount_code("user_1", "INVALID_CODE_123")
    assert "Error" in res
    assert "is not a valid discount code" in res


def test_redeem_discount_already_redeemed():
    """Verify that single-use constraints block already redeemed codes from double-claiming."""
    # First redemption (valid)
    res1 = redeem_discount_code("user_1", "WELCOME50")
    assert "Success" in res1

    # Second redemption attempt (should be blocked)
    res2 = redeem_discount_code("user_1", "WELCOME50")
    assert "Error" in res2
    assert "has already been redeemed" in res2


def test_redeem_discount_inactive_code():
    """Verify that state consistency boundaries block redemption of deactivated discount codes."""
    # Deactivate the code first
    DISCOUNT_CODES["WELCOME50"]["active"] = False

    res = redeem_discount_code("user_1", "WELCOME50")
    assert "Error" in res
    assert "is currently inactive and cannot be redeemed" in res
    assert DISCOUNT_CODES["WELCOME50"]["redeemed"] is False


def test_redeem_discount_normalization():
    """Verify that the tool correctly normalizes mixed casing and whitespace formatting on inputs."""
    res = redeem_discount_code("user_1", "  welcome50  ")
    assert "Success" in res
    assert DISCOUNT_CODES["WELCOME50"]["redeemed"] is True
