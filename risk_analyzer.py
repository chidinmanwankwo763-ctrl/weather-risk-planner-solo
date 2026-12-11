"""Decides how risky an outdoor activity is for the forecast."""

# How much each weather factor matters for each activity (bigger = matters more). A bigger number means the factor counts more against it. 0 means it's ignored.
WEIGHTS = {
    "football":      {"rain": 1.0, "heat": 1.5, "wind": 0.5, "uv": 1.0},
    "jogging":       {"rain": 1.0, "heat": 1.5, "wind": 0.5, "uv": 1.0},
    "farming":       {"rain": 0.5, "heat": 1.0, "wind": 0.5, "uv": 1.0},
    "picnic":        {"rain": 1.5, "heat": 1.0, "wind": 1.0, "uv": 1.0},
    "travelling":    {"rain": 1.5, "heat": 0.5, "wind": 1.0, "uv": 0.0},
    "outdoor event": {"rain": 1.5, "heat": 1.0, "wind": 1.5, "uv": 0.5},
}


def _band(value, limits):
    """Return 0 to 3: how many of the limits the value reaches."""
    return sum(1 for limit in limits if value >= limit)


class ActivityRiskAnalyzer:
    """Rates an outdoor activity as Safe, Manageable, Risky or Avoid."""

    SUPPORTED_ACTIVITIES = list(WEIGHTS.keys())   # the activity names, taken from WEIGHTS

    def _check_activity(self, activity):
        """Tidy the activity name and make sure we support it."""
        activity = (activity or "").strip().lower()
        if activity not in WEIGHTS:
            raise ValueError(f"Unsupported activity: '{activity}'.")
        return activity

    def score_hour(self, hour, activity):
        """Score one hour. Returns (score, list of reasons)."""
        weights = WEIGHTS[self._check_activity(activity)]
        score = 0.0
        reasons = []

        # rain: 20%, 40%, 70% chance are the limits for 1, 2, 3 points
        rain = _band(hour["rain_probability"], (20, 40, 70))
        if rain and weights["rain"]:   # only count it if this activity cares
            score += rain * weights["rain"]
            reasons.append(f"{hour['rain_probability']}% chance of rain")

        # heat: 31, 34, 38 degrees Celsius
        heat = _band(hour["temperature"], (31, 34, 38))
        if heat and weights["heat"]:   # only count it if this activity cares
            score += heat * weights["heat"]
            reasons.append(f"high temperature ({hour['temperature']:.0f}\u00b0C)")

        # wind: 25, 35, 50 km/h
        wind = _band(hour["wind_speed"], (25, 35, 50))
        if wind and weights["wind"]:   # only count it if this activity cares
            score += wind * weights["wind"]
            reasons.append(f"strong wind ({hour['wind_speed']:.0f} km/h)")

        # UV index: 6, 8, 11 (the standard "high", "very high", "extreme" levels)
        uv = _band(hour["uv_index"], (6, 8, 11))
        if uv and weights["uv"]:   # only count it if this activity cares
            score += uv * weights["uv"]
            reasons.append(f"high UV index ({hour['uv_index']:.0f})")

        # weather code 95 and above means thunderstorm: always a big penalty
        if hour["weather_code"] >= 95:
            score += 4
            reasons.append("thunderstorm")
        elif hour["weather_code"] in (45, 48):          # fog
            score += 1.5 * (2 if weights["rain"] >= 1.5 else 1)   # worse for travel and events
            reasons.append("fog")

        return score, reasons

    @staticmethod
    def level_from_score(score):
        """Turn a score into a risk level."""
        if score < 2:
            return "Safe"
        if score < 4:
            return "Manageable"
        if score < 6:
            return "Risky"
        return "Avoid"

    def analyze(self, forecast, activity, date=None):
        """Rate the activity for a date (the first date if none is given).

        Returns a dictionary: level, reason, score.
        """
        activity = self._check_activity(activity)
        if date is None:
            date = forecast.get_dates()[0]
        hours = forecast.get_hours_for_date(date)
        daytime = [h for h in hours if 6 <= int(h["time"][11:13]) <= 20] or hours

        # score every daytime hour, worst first
        scored = sorted((self.score_hour(h, activity) for h in daytime),
                        key=lambda item: item[0], reverse=True)
        worst = scored[:3]                                  # the three worst hours
        score = sum(s for s, _ in worst) / len(worst)       # their average = the day's score

        # use the reasons from the single worst hour
        reasons = list(worst[0][1])

        level = self.level_from_score(score)
        if reasons:
            reason = f"{level} for {activity}: " + ", ".join(reasons[:4]) + "."
        else:
            reason = f"{level} for {activity}: the weather looks calm all day."
        return {"level": level, "reason": reason, "score": round(score, 1)}