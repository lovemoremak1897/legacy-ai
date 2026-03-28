from database import SessionLocal
from models import Metric

db = SessionLocal()

try:
    data = [
        Metric(user_id=1, metric_name="daily_sales", metric_value=1200, metric_unit="USD", source="manual"),
        Metric(user_id=1, metric_name="daily_sales", metric_value=1350, metric_unit="USD", source="manual"),
        Metric(user_id=1, metric_name="daily_sales", metric_value=1500, metric_unit="USD", source="manual"),
        Metric(user_id=1, metric_name="new_leads", metric_value=8, metric_unit="count", source="manual"),
        Metric(user_id=1, metric_name="new_leads", metric_value=11, metric_unit="count", source="manual"),
        Metric(user_id=1, metric_name="new_leads", metric_value=15, metric_unit="count", source="manual"),
    ]

    db.add_all(data)
    db.commit()
    print("Metrics seeded successfully.")

finally:
    db.close()