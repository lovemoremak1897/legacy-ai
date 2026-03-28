from database import SessionLocal
from models import User, MemoryItem, Metric, Prediction, Briefing


def generate_briefing(user_id: int):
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

        predictions = (
            db.query(Prediction)
            .filter(Prediction.user_id == user_id)
            .order_by(Prediction.created_at.asc())
            .all()
        )

        memory_items = (
            db.query(MemoryItem)
            .filter(MemoryItem.user_id == user_id)
            .order_by(MemoryItem.importance.desc(), MemoryItem.updated_at.desc())
            .all()
        )

        latest_metrics = {}
        trends = {}
        risks = []
        opportunities = []

        metric_groups = {}
        for m in metrics:
            metric_groups.setdefault(m.metric_name, []).append(m.metric_value)

        for name, values in metric_groups.items():
            latest_metrics[name] = values[-1]

            if len(values) >= 2:
                trend = values[-1] - values[-2]
                trends[name] = trend

                if trend < 0:
                    risks.append(f"{name} is declining")
                elif trend > 0:
                    opportunities.append(f"{name} is improving")

        health_score = 70
        health_score += sum(5 for t in trends.values() if t > 0)
        health_score -= sum(5 for t in trends.values() if t < 0)
        health_score = max(0, min(100, health_score))

        prediction_lines = []
        for p in predictions[-10:]:
            prediction_lines.append(
                f"{p.target_name}: predicted next value {p.predicted_value} (confidence {p.confidence})"
            )

        memory_lines = []
        for item in memory_items[:10]:
            memory_lines.append(f"{item.category} - {item.memory_key}: {item.memory_value}")

        priorities = []
        for metric_name, metric_value in latest_metrics.items():
            priorities.append(f"Monitor {metric_name}: current value {metric_value}")

        recommendations = []

        if "daily_sales" in latest_metrics:
            if latest_metrics["daily_sales"] < 1300:
                recommendations.append("Increase sales follow-ups and client outreach.")
            else:
                recommendations.append("Push upsell and conversion efforts on strong sales momentum.")

        if "new_leads" in latest_metrics:
            if latest_metrics["new_leads"] < 10:
                recommendations.append("Increase lead generation campaigns.")
            else:
                recommendations.append("Improve conversion process for incoming leads.")

        if predictions:
            recommendations.append("Use forecast trends to guide daily planning and prioritization.")

        summary = (
            f"LEGACY executive briefing for {user.name}. "
            f"{len(metrics)} metrics tracked, {len(predictions)} predictions available, "
            f"overall health score is {health_score}."
        )

        briefing = Briefing(
            summary=summary,
            priorities="\n".join(priorities),
            risks="\n".join(risks) if risks else "No major risks detected.",
            opportunities="\n".join(opportunities + prediction_lines + memory_lines)
            if (opportunities or prediction_lines or memory_lines)
            else "No major opportunities detected.",
            recommendations="\n".join(recommendations) if recommendations else "No recommendations available.",
            health_score=health_score,
        )

        db.add(briefing)
        db.commit()
        db.refresh(briefing)

        print("Briefing created successfully.")
        print("Briefing ID:", briefing.id)
        print("Summary:", briefing.summary)
        print("Health Score:", briefing.health_score)

    finally:
        db.close()


if __name__ == "__main__":
    generate_briefing(user_id=1)