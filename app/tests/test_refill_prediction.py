from datetime import date

from app.services.refill_prediction_service import (
    predict_refill
)


def run_tests():

    today = date(2026, 7, 1)

    result = predict_refill([], as_of=today)
    assert result["status"] == "INSUFFICIENT_DATA"
    print("PASS: Empty history")

    result = predict_refill(
        ["2026-05-01", "2026-06-01"],
        as_of=today
    )
    assert result["status"] == "INSUFFICIENT_DATA"
    print("PASS: Insufficient observations")

    result = predict_refill(
        [
            "2026-04-01",
            "2026-05-01",
            "2026-05-31"
        ],
        as_of=today
    )
    assert result["status"] == "PREDICTED"
    assert result["predicted_refill_date"] == "2026-06-30"
    assert result["confidence_level"] == "LOW"
    print("PASS: Regular purchase prediction")

    result = predict_refill(
        [
            "2026-01-01",
            "2026-01-31",
            "2026-03-02",
            "2026-04-01",
            "2026-05-01",
            "2026-05-31"
        ],
        as_of=today
    )
    assert result["confidence_level"] == "HIGH"
    print("PASS: Consistent purchase intervals")

    result = predict_refill(
        [
            "2026-05-01",
            "2026-05-01",
            "2026-05-01"
        ],
        as_of=today
    )
    assert result["status"] == "INSUFFICIENT_DATA"
    print("PASS: Duplicate purchase dates")

    result = predict_refill(
        [
            "invalid",
            None,
            "2027-01-01",
            "2026-05-01"
        ],
        as_of=today
    )
    assert result["observation_count"] == 1
    print("PASS: Invalid and future dates")

    result = predict_refill(
        [
            "2026-01-01",
            "2026-01-02",
            "2026-06-01",
            "2026-06-02"
        ],
        as_of=today
    )
    assert result["confidence_level"] == "LOW"
    print("PASS: Irregular purchase intervals")

    print("\nALL 7 REFILL PREDICTION TESTS PASSED")


if __name__ == "__main__":
    run_tests()