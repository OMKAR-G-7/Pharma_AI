from datetime import date, timedelta
from statistics import median, mean, pstdev


def predict_refill(purchase_dates, as_of=None):

    if as_of is None:
        as_of = date.today()

    valid_dates = set()

    for value in purchase_dates:

        try:

            parsed = date.fromisoformat(str(value)[:10])

            if parsed <= as_of:
                valid_dates.add(parsed)

        except (ValueError, TypeError):
            continue

    dates = sorted(valid_dates)

    if len(dates) < 3:

        return {
            "status": "INSUFFICIENT_DATA",
            "observation_count": len(dates),
            "required_observations": 3
        }

    intervals = [
        (dates[index] - dates[index - 1]).days
        for index in range(1, len(dates))
    ]

    average_interval = mean(intervals)

    predicted_interval = median(intervals)

    variability = (
        pstdev(intervals) / average_interval
        if average_interval > 0
        else 1
    )

    if len(dates) >= 6 and variability <= 0.15:

        confidence = "HIGH"

    elif len(dates) >= 4 and variability <= 0.30:

        confidence = "MEDIUM"

    else:

        confidence = "LOW"

    predicted_date = dates[-1] + timedelta(
        days=max(1, round(predicted_interval))
    )

    return {
        "status": "PREDICTED",
        "last_purchase_date": dates[-1].isoformat(),
        "predicted_refill_date": predicted_date.isoformat(),
        "average_interval_days": round(average_interval, 2),
        "median_interval_days": predicted_interval,
        "observation_count": len(dates),
        "confidence_level": confidence,
        "interval_variability": round(variability, 4),
        "prediction_method": "MEDIAN_PURCHASE_INTERVAL",
        "days_until_prediction": (
            predicted_date - as_of
        ).days,
        "disclaimer": (
            "Estimated repurchase date based on purchasing "
            "history. Not a medication schedule or medical advice."
        )
    }