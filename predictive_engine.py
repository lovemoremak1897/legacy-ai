from collections import defaultdict
from database import SessionLocal
from models import Metric, Prediction, User


def generate_simple_predictions(user_id: int):
    db = SessionLocal()

    try:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            print("User not found")
            return

        metrics = (
            db.query(Metric)
            .filter(Metric.user_id == user_id)
            .order_by(Metric.recorded_at.asc())
            .all()
        )

        grouped = defaultdict(list)
        for metric in metrics:
            grouped[metric.metric_name].append(metric.metric_value)

        created = 0

        for metric_name, values in grouped.items():
            if len(values) < 2:
                continue

            avg_value = sum(values) / len(values)
            recent = values[-1]
            previous = values[-2]

            trend = recent - previous
            predicted_next = recent + trend

            basis = (
                f"Prediction based on last two values for '{metric_name}'. "
                f"Previous={previous}, Recent={recent}, Trend={trend}, Average={avg_value}."
            )

            prediction = Prediction(
                user_id=user_id,
                prediction_type="trend_forecast",
                target_name=metric_name,
                predicted_value=predicted_next,
                confidence=0.6,
                basis=basis,
            )
            db.add(prediction)
            created += 1

        db.commit()
        print(f"Created {created} predictions.")

    finally:
        db.close()


if __name__ == "__main__":
    generate_simple_predictions(user_id=1)