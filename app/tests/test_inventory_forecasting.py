from app.services.inventory_forecasting_service import (
    forecast_inventory
)


def run_tests():

    result = forecast_inventory(20, [])

    assert result["status"] == "INSUFFICIENT_DATA"
    assert result["suggested_restock_quantity"] == 0

    print("PASS: Missing demand history")

    result = forecast_inventory(100, [2] * 30)

    assert result["average_daily_demand"] == 2
    assert result["forecast_demand"] == 60
    assert result["status"] == "HEALTHY"

    print("PASS: Stable demand forecasting")

    result = forecast_inventory(0, [2] * 30)

    assert result["status"] == "OUT_OF_STOCK"
    assert result["suggested_restock_quantity"] > 0

    print("PASS: Out-of-stock detection")

    result = forecast_inventory(10, [2] * 30)

    assert result["status"] == "RESTOCK_REQUIRED"

    print("PASS: Reorder threshold detection")

    result = forecast_inventory(20, [2] * 30)

    assert result["estimated_days_remaining"] == 10

    print("PASS: Stock depletion estimation")

    result = forecast_inventory(20, [0] * 30)

    assert result["forecast_demand"] == 0
    assert result["estimated_days_remaining"] is None
    assert result["suggested_restock_quantity"] == 0

    print("PASS: Zero demand handling")

    result = forecast_inventory(10, [2] * 5)

    assert result["confidence"] == "LOW"
    assert result["requires_review"] is True

    print("PASS: Insufficient confidence protection")

    result = forecast_inventory(100, [2] * 60)

    assert result["confidence"] == "HIGH"

    print("PASS: Consistent observation coverage")

    result = forecast_inventory(30, [2] * 30)

    assert result["status"] == "MONITOR"

    print("PASS: Future shortage monitoring")

    try:

        forecast_inventory(-1, [2] * 30)

    except ValueError:

        print("PASS: Invalid stock rejected")

    else:

        raise AssertionError("Negative stock accepted")

    try:

        forecast_inventory(10, [2, -1])

    except ValueError:

        print("PASS: Invalid demand rejected")

    else:

        raise AssertionError("Negative demand accepted")

    print("\nALL 11 INVENTORY FORECASTING TESTS PASSED")


if __name__ == "__main__":
    run_tests()