from collections import defaultdict
from datetime import datetime, timedelta, timezone
from flask import Blueprint, g, jsonify, request
from app.models.meal import MealAnalysis
from app.nutrition.food_database import search_foods
from app.utils.auth_helpers import token_required

nutrition_bp = Blueprint("nutrition", __name__, url_prefix="/api/nutrition")


@nutrition_bp.route("/foods", methods=["GET"])
@token_required
def list_foods():
    query = request.args.get("q", "")
    try:
        limit = min(50, max(1, int(request.args.get("limit", 20))))
    except ValueError:
        limit = 20
    return jsonify({"foods": search_foods(query, limit=limit)}), 200


@nutrition_bp.route("/daily", methods=["GET"])
@token_required
def daily_nutrition():
    user = g.current_user
    date_str = request.args.get("date")
    if date_str:
        try:
            target_date = datetime.strptime(date_str, "%Y-%m-%d").date()
        except ValueError:
            return jsonify({"error": "Invalid date format. Use YYYY-MM-DD."}), 400
    else:
        target_date = datetime.now(timezone.utc).date()

    start_dt = datetime.combine(target_date, datetime.min.time(), tzinfo=timezone.utc)
    end_dt = datetime.combine(target_date, datetime.max.time(), tzinfo=timezone.utc)

    meals_today = (
        MealAnalysis.query.filter(
            MealAnalysis.user_id == user.id,
            MealAnalysis.analyzed_at >= start_dt,
            MealAnalysis.analyzed_at <= end_dt,
        )
        .order_by(MealAnalysis.analyzed_at.desc())
        .all()
    )

    all_meals_count = MealAnalysis.query.filter_by(user_id=user.id).count()

    totals = {"calories": 0.0, "protein": 0.0, "carbs": 0.0, "fat": 0.0, "fiber": 0.0, "sugar": 0.0}
    meal_wise = defaultdict(float)
    for m in meals_today:
        totals["calories"] += m.total_calories
        totals["protein"] += m.total_protein
        totals["carbs"] += m.total_carbs
        totals["fat"] += m.total_fat
        totals["fiber"] += m.total_fiber
        totals["sugar"] += m.total_sugar
        meal_wise[m.meal_type or "Other"] += m.total_calories

    return jsonify({
        "date": target_date.isoformat(),
        "total_meals_all_time": all_meals_count,
        "meals_today_count": len(meals_today),
        "totals": {k: round(v, 1) for k, v in totals.items()},
        "targets": {
            "calories": user.daily_calorie_target,
            "protein": user.daily_protein_target,
            "carbs": user.daily_carbs_target,
            "fat": user.daily_fat_target,
        },
        "meal_wise_calories": [
            {"meal_type": mt, "calories": round(cal, 1)}
            for mt, cal in meal_wise.items()
        ],
        "recent_meals": [m.to_dict(include_items=False) for m in meals_today[:5]],
    }), 200


@nutrition_bp.route("/weekly", methods=["GET"])
@token_required
def weekly_nutrition():
    user = g.current_user
    today = datetime.now(timezone.utc).date()
    start_date = today - timedelta(days=6)
    start_dt = datetime.combine(start_date, datetime.min.time(), tzinfo=timezone.utc)

    meals = (
        MealAnalysis.query.filter(
            MealAnalysis.user_id == user.id,
            MealAnalysis.analyzed_at >= start_dt,
        )
        .order_by(MealAnalysis.analyzed_at.asc())
        .all()
    )

    by_day = {}
    for offset in range(7):
        d = start_date + timedelta(days=offset)
        by_day[d.isoformat()] = {
            "date": d.isoformat(),
            "label": d.strftime("%a"),
            "calories": 0.0,
            "protein": 0.0,
            "carbs": 0.0,
            "fat": 0.0,
            "meals": 0,
        }

    meal_type_totals = defaultdict(float)
    for m in meals:
        d_key = m.analyzed_at.date().isoformat()
        if d_key in by_day:
            by_day[d_key]["calories"] += m.total_calories
            by_day[d_key]["protein"] += m.total_protein
            by_day[d_key]["carbs"] += m.total_carbs
            by_day[d_key]["fat"] += m.total_fat
            by_day[d_key]["meals"] += 1
        meal_type_totals[m.meal_type or "Other"] += m.total_calories

    trend = []
    for d_key in sorted(by_day.keys()):
        row = by_day[d_key]
        trend.append({
            "date": row["date"],
            "label": row["label"],
            "calories": round(row["calories"], 1),
            "protein": round(row["protein"], 1),
            "carbs": round(row["carbs"], 1),
            "fat": round(row["fat"], 1),
            "meals": row["meals"],
        })

    recent_all = (
        MealAnalysis.query.filter_by(user_id=user.id)
        .order_by(MealAnalysis.analyzed_at.desc())
        .limit(6)
        .all()
    )

    return jsonify({
        "start_date": start_date.isoformat(),
        "end_date": today.isoformat(),
        "daily_trends": trend,
        "meal_wise_distribution": [
            {"meal_type": k, "calories": round(v, 1)}
            for k, v in meal_type_totals.items()
        ],
        "recent_meals": [m.to_dict(include_items=True) for m in recent_all],
        "targets": {
            "calories": user.daily_calorie_target,
            "protein": user.daily_protein_target,
            "carbs": user.daily_carbs_target,
            "fat": user.daily_fat_target,
        },
    }), 200
