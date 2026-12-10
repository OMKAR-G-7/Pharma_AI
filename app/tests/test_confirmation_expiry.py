from app.services.confirmation_service import (
    confirmation_expired,
    stamp_confirmation,
    EXPIRING_STAGES
)


def run_tests():

    pending = {
        "stage": "CONFIRM_VOICE_ORDER",
        "medicine": "DEMO Paracetamol",
        "quantity": 2
    }

    stamped = stamp_confirmation(
        pending,
        now=1000
    )

    assert stamped["confirmation_created_at"] == 1000
    assert "confirmation_created_at" not in pending

    print("PASS: New confirmation timestamp")

    assert not confirmation_expired(
        stamped,
        now=1100
    )

    print("PASS: Valid confirmation accepted")

    assert not confirmation_expired(
        stamped,
        now=1299
    )

    print("PASS: Confirmation valid before expiry")

    assert confirmation_expired(
        stamped,
        now=1300
    )

    print("PASS: Five-minute expiry boundary")

    assert confirmation_expired(
        stamped,
        now=1500
    )

    print("PASS: Expired confirmation rejected")

    assert confirmation_expired(
        pending,
        now=1100
    )

    print("PASS: Legacy confirmation rejected")

    repeated = stamp_confirmation(
        stamped,
        previous_pending=stamped,
        now=1200
    )

    assert repeated["confirmation_created_at"] == 1000

    print("PASS: Repeated response does not extend expiry")

    changed = stamp_confirmation(
        {
            **pending,
            "quantity": 3
        },
        previous_pending=stamped,
        now=1200
    )

    assert changed["confirmation_created_at"] == 1200

    print("PASS: Changed request gets new timestamp")

    next_stage = stamp_confirmation(
        {
            **stamped,
            "stage": "CHECKOUT_VALIDATED"
        },
        previous_pending=stamped,
        now=1200
    )

    assert next_stage["confirmation_created_at"] == 1200

    print("PASS: New confirmation stage gets timestamp")

    assert not confirmation_expired(
        {
            "stage": "ADDED_TO_CART"
        },
        now=2000
    )

    print("PASS: Completed cart addition does not expire")

    assert not confirmation_expired(
        {
            "stage": "CHECKOUT_ON_HOLD"
        },
        now=2000
    )

    print("PASS: Prescription hold remains available")

    assert confirmation_expired(
        stamped,
        now=900
    )

    print("PASS: Future timestamp rejected")

    for invalid in [
        None,
        "1000",
        True,
        float("nan"),
        float("inf")
    ]:

        assert confirmation_expired(
            {
                **pending,
                "confirmation_created_at": invalid
            },
            now=1100
        )

    print("PASS: Invalid timestamps rejected")

    for stage in EXPIRING_STAGES:

        test_pending = stamp_confirmation(
            {"stage": stage},
            now=1000
        )

        assert confirmation_expired(
            test_pending,
            now=1300
        )

    print("PASS: All confirmation stages protected")

    assert stamp_confirmation(None) is None
    assert not confirmation_expired(None)

    print("PASS: Empty pending state handled")

    print("\nALL CONFIRMATION EXPIRY TESTS PASSED")


if __name__ == "__main__":

    run_tests()