"""Gives recommendations: best time, safety advice and a packing list."""

from risk_analyzer import ActivityRiskAnalyzer

# The hours of the day when each activity makes sense (start hour, end hour)
ACTIVITY_WINDOWS = {
    "football": (6, 20),
    "jogging": (5, 20),
    "farming": (5, 18),
    "picnic": (8, 18),
    "travelling": (5, 20),
    "outdoor event": (9, 21),
}

# Things to pack for each activity, whatever the weather
BASE_ITEMS = {
    "football": ["Football boots", "Jersey and shorts", "Shin guards", "Water bottle"],
    "jogging": ["Running shoes", "Light sportswear", "Water bottle", "Phone and earphones"],
    "farming": ["Hat", "Gloves", "Rubber boots", "Water bottle", "Tools"],
    "picnic": ["Picnic mat", "Food and snacks", "Water bottle", "Trash bag"],
    "travelling": ["ID and tickets", "Phone charger", "Water bottle", "Snacks"],
    "outdoor event": ["Chairs or mats", "Phone charger", "Water bottle", "First aid kit"],
}


class RecommendationEngine:
    """Builds recommendations from the forecast and the chosen activity."""

    def __init__(self):
        self.analyzer = ActivityRiskAnalyzer()   # we reuse its hour-scoring rules

    def best_time(self, forecast, activity, date=None):
        """Find the best time of day for the activity.

        Returns a dictionary: time (like "07:00 - 09:00") and reason.
        """
        activity = activity.strip().lower()
        if date is None:
            date = forecast.get_dates()[0]

        # only look at hours when the activity makes sense
        start, end = ACTIVITY_WINDOWS[activity]
        candidates = [h for h in forecast.get_hours_for_date(date)
                      if start <= int(h["time"][11:13]) <= end]
        if not candidates:
            candidates = forecast.get_hours_for_date(date)

        # score each hour; the best hour is the one with the LOWEST risk score
        scored = [(self.analyzer.score_hour(h, activity), h) for h in candidates]
        (best_score, best_reasons), best_hour = min(scored, key=lambda item: item[0][0])

        # stretch the window over neighbouring hours that are equally good
        first = int(best_hour["time"][11:13])
        last = first
        by_hour = {int(h["time"][11:13]): s[0] for s, h in scored}
        while by_hour.get(first - 1) == best_score:
            first -= 1
        while by_hour.get(last + 1) == best_score:
            last += 1

        if best_reasons:
            reason = "Best available, but watch out for: " + ", ".join(best_reasons) + "."
        else:
            reason = "Calm conditions with low rain, heat, wind and UV."
        return {"time": f"{first:02d}:00 - {last + 1:02d}:00", "reason": reason}

    def safety_advice(self, forecast, activity, risk_level, date=None):
        """Return weather-based safety advice as a list of sentences."""
        summary = forecast.summary(date)
        advice = []

        # general advice from the overall risk level
        if risk_level == "Avoid":
            advice.append("Avoid this activity today. Postpone it if you can.")
        elif risk_level == "Risky":
            advice.append("Only go ahead if you must, and keep a close eye on the weather.")

        # specific advice from each weather factor
        if summary["conditions"].lower().find("thunder") != -1:
            advice.append("Thunderstorm expected: stay indoors during lightning.")
        if summary["max_rain_probability"] >= 40:
            advice.append("Rain is likely: carry rain protection and avoid slippery ground.")
        if summary["max_temperature"] >= 34:
            advice.append("Very hot: drink water often and rest in the shade.")
        elif summary["max_temperature"] >= 31:
            advice.append("Warm weather: stay hydrated.")
        if summary["max_uv_index"] >= 6:
            advice.append("Strong sun: wear sunscreen and avoid midday hours.")
        if summary["max_wind_speed"] >= 35:
            advice.append("Strong winds: secure loose items and avoid open, exposed areas.")

        if not advice:
            advice.append("Conditions are good. Enjoy your activity and stay hydrated.")
        return advice

    def packing_checklist(self, forecast, activity, date=None):
        """Return a packing checklist for the activity and the weather."""
        summary = forecast.summary(date)
        items = list(BASE_ITEMS[activity.strip().lower()])   # start with the basics

        # add items depending on the weather
        if summary["max_rain_probability"] >= 40:
            items += ["Umbrella or raincoat", "Waterproof bag"]
        if summary["max_uv_index"] >= 6:
            items += ["Sunscreen", "Sunglasses", "Cap or hat"]
        if summary["max_temperature"] >= 31:
            items += ["Extra water", "Towel"]
        if summary["min_temperature"] <= 18:
            items += ["Light jacket"]
        if summary["max_wind_speed"] >= 35:
            items += ["Windbreaker"]

        unique = []
        for item in items:               # remove duplicates but keep the order
            if item not in unique:
                unique.append(item)
        return unique