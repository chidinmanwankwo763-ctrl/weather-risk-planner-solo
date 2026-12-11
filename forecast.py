"""Turns the raw API data into a clean Forecast object."""

from exceptions import MissingDataError

# Open-Meteo gives weather as numbers; this turns them into words
WEATHER_CODES = {
    0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Freezing fog",
    51: "Light drizzle", 53: "Drizzle", 55: "Heavy drizzle",
    61: "Light rain", 63: "Rain", 65: "Heavy rain",
    71: "Light snow", 73: "Snow", 75: "Heavy snow",
    80: "Light rain showers", 81: "Rain showers", 82: "Violent rain showers",
    95: "Thunderstorm", 96: "Thunderstorm with hail", 99: "Severe thunderstorm with hail",
}


def describe_code(code):
    """Turn a weather code number into words."""
    return WEATHER_CODES.get(code, "Unknown conditions")


class Forecast:
    """Holds the cleaned forecast data for one location."""

    def __init__(self, raw_data):
        # pull the lists out of the raw data; a missing key means the data is incomplete
        try:
            hourly = raw_data["hourly"]
            times = hourly["time"]
            temps = hourly["temperature_2m"]
            rain = hourly["precipitation_probability"]
            wind = hourly["wind_speed_10m"]
            uv = hourly["uv_index"]
            codes = hourly["weather_code"]
        except (KeyError, TypeError):
            raise MissingDataError("The forecast data is missing expected fields.")

        # combine the separate lists into one dictionary per hour
        self._hours = []
        for i, time in enumerate(times):
            if temps[i] is None:
                continue                      # skip hours with no temperature
            self._hours.append({
                "time": time,                 # e.g. "2026-12-11T14:00"
                "temperature": temps[i],
                "rain_probability": rain[i] or 0,   # "or 0" replaces missing values
                "wind_speed": wind[i] or 0,
                "uv_index": uv[i] or 0,
                "weather_code": codes[i] if codes[i] is not None else 0,
            })
        if not self._hours:
            raise MissingDataError("The forecast contains no usable hours.")

    def get_hourly_data(self):
        """Return a list with one dictionary per hour."""
        return list(self._hours)              # a copy, so outside code can't change ours

    def get_hour(self, hour_index):
        """Return the dictionary for a single hour."""
        try:
            return self._hours[hour_index]
        except IndexError:
            raise MissingDataError(f"No data for hour number {hour_index}.")

    def get_dates(self):
        """Return the dates in the forecast, in order (YYYY-MM-DD)."""
        dates = []
        for hour in self._hours:
            day = hour["time"][:10]           # first 10 characters = the date
            if day not in dates:
                dates.append(day)
        return dates

    def get_hours_for_date(self, date):
        """Return only the hours that belong to one date."""
        hours = [h for h in self._hours if h["time"].startswith(date)]
        if not hours:
            raise MissingDataError(f"No forecast data for {date}.")
        return hours

    def summary(self, date=None):
        """Return the daytime (06:00 to 20:00) highs for a date. Uses the first date if none is given."""
        if date is None:
            date = self.get_dates()[0]
        hours = self.get_hours_for_date(date)
        # keep the daytime hours only, so cool nights don't distort the numbers
        daytime = [h for h in hours if 6 <= int(h["time"][11:13]) <= 20] or hours
        return {
            "date": date,
            "max_temperature": max(h["temperature"] for h in daytime),
            "min_temperature": min(h["temperature"] for h in daytime),
            "max_rain_probability": max(h["rain_probability"] for h in daytime),
            "max_wind_speed": max(h["wind_speed"] for h in daytime),
            "max_uv_index": max(h["uv_index"] for h in daytime),
            "conditions": describe_code(max(h["weather_code"] for h in daytime)),
        }