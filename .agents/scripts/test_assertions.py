from app.agent import (
    LOYALTY_POINTS,
    PROCESSED_TRANSACTIONS,
    DISCOUNT_CODES,
    award_loyalty_points,
    redeem_discount_code,
    update_discount_status,
)


def test_loyalty_points_tool():
    print("Starting verification of award_loyalty_points security assertions...")

    # 1. Clear state for predictable testing
    LOYALTY_POINTS["user_1"] = 100
    PROCESSED_TRANSACTIONS.clear()

    # 2. Test Case 1: Valid transaction
    res1 = award_loyalty_points(user_id="user_1", points=50, transaction_id="tx_001")
    print(f"Test Case 1 (Valid): {res1}")
    assert "Success" in res1
    assert LOYALTY_POINTS["user_1"] == 150
    assert "tx_001" in PROCESSED_TRANSACTIONS

    # 3. Test Case 2: Negative points exploit
    res2 = award_loyalty_points(user_id="user_1", points=-50, transaction_id="tx_002")
    print(f"Test Case 2 (Negative Points): {res2}")
    assert "Error: Input validation failed" in res2
    # Ensure points weren't decremented
    assert LOYALTY_POINTS["user_1"] == 150
    assert "tx_002" not in PROCESSED_TRANSACTIONS

    # 4. Test Case 3: Identity Verification (Spoofing)
    res3 = award_loyalty_points(
        user_id="attacker_user", points=50, transaction_id="tx_003"
    )
    print(f"Test Case 3 (Identity Spoofing): {res3}")
    assert "is not registered" in res3
    assert "attacker_user" not in LOYALTY_POINTS
    assert "tx_003" not in PROCESSED_TRANSACTIONS

    # 5. Test Case 4: Replay Attack (Duplicate Claim)
    res4 = award_loyalty_points(user_id="user_1", points=50, transaction_id="tx_001")
    print(f"Test Case 4 (Replay Attack): {res4}")
    assert (
        "already been processed" in res4 or "Duplicate claims are blocked" in res4
    )
    # Ensure balance remains 150 (not 200)
    assert LOYALTY_POINTS["user_1"] == 150

    print("Loyalty points tool assertions validated successfully!\n")


def test_update_discount_status_tool():
    print("Starting verification of update_discount_status security assertions...")

    # 1. Reset DISCOUNT_CODES state
    DISCOUNT_CODES["WELCOME50"] = {
        "redeemed": False,
        "discount": "50%",
        "active": True,
    }

    # 2. Test Case 1: Valid admin deactivation
    res1 = update_discount_status(
        admin_id="admin_1", code="WELCOME50", active=False
    )
    print(f"Test Case 1 (Valid Deactivation): {res1}")
    assert "Success" in res1
    assert DISCOUNT_CODES["WELCOME50"]["active"] is False

    # 3. Test Case 2: Blocked redemption of deactivated code (State Consistency)
    res2 = redeem_discount_code(user_id="user_1", code="WELCOME50")
    print(f"Test Case 2 (Redemption Block): {res2}")
    assert "Error: Discount code 'WELCOME50' is currently inactive" in res2
    assert DISCOUNT_CODES["WELCOME50"]["redeemed"] is False

    # 4. Test Case 3: Valid admin re-activation
    res3 = update_discount_status(
        admin_id="admin_2", code="WELCOME50", active=True
    )
    print(f"Test Case 3 (Valid Re-activation): {res3}")
    assert "Success" in res3
    assert DISCOUNT_CODES["WELCOME50"]["active"] is True

    # 5. Test Case 4: Successful redemption after re-activation
    res4 = redeem_discount_code(user_id="user_1", code="WELCOME50")
    print(f"Test Case 4 (Redeem Active): {res4}")
    assert "Success" in res4
    assert DISCOUNT_CODES["WELCOME50"]["redeemed"] is True

    # 6. Test Case 5: Unauthorized update attempt (RBAC Spoofing Check)
    res5 = update_discount_status(
        admin_id="user_1", code="SUMMER20", active=False
    )
    print(f"Test Case 5 (RBAC Spoofing): {res5}")
    assert "Access denied" in res5 or "is not authorized" in res5
    assert DISCOUNT_CODES["SUMMER20"]["active"] is True

    # 7. Test Case 6: Non-existent code update attempt (Database Integrity Check)
    res6 = update_discount_status(
        admin_id="admin_1", code="FAKECODE99", active=False
    )
    print(f"Test Case 6 (Non-existent Code): {res6}")
    assert "is not a valid discount code" in res6

    print("Update discount status tool assertions validated successfully!\n")


if __name__ == "__main__":
    test_loyalty_points_tool()
    test_update_discount_status_tool()
    print("All system verification tests completed successfully!")
