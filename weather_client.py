"""Gets weather data from the Open-Meteo API (no API key needed)."""

import requests      # the library that sends requests over the internet

from exceptions import InvalidLocationError, NetworkError, APIResponseError

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"   # city name -> coordinates
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"            # coordinates -> weather

class WeatherClient:
    """Talks to the Open-Meteo API."""

    def __init__(self, timeout=10):
        self.timeout = timeout   # give up after 10 seconds instead of waiting forever

    def _get_json(self, url, params):
        """Send a request and return the JSON answer. Turns failures into our own errors."""
        try:
            response = requests.get(url, params=params, timeout=self.timeout)
        except (requests.exceptions.ConnectionError, requests.exceptions.Timeout):
            # no internet, or the server took too long
            raise NetworkError("No internet connection or the request timed out.")
        except requests.exceptions.RequestException as error:
            # any other problem with sending the request
            raise NetworkError(f"Request failed: {error}")

        if response.status_code != 200:                 # 200 means "OK"
            raise APIResponseError(f"API returned status {response.status_code}.")
        try:
            return response.json()                      # turn the text answer into a dictionary
        except ValueError:
            raise APIResponseError("API returned data that is not valid JSON.")

    def get_coordinates(self, location):
        """Convert a place name into coordinates.

        Returns a dictionary: name, country, latitude, longitude.
        """
        if not location:
            raise InvalidLocationError("No location was given.")

        data = self._get_json(
            GEOCODING_URL,
            {"name": location, "count": 1, "language": "en", "format": "json"},
        )
        results = data.get("results")        # missing when the city isn't found
        if not results:
            raise InvalidLocationError(f"Location '{location}' was not found.")

        place = results[0]                   # take the best match
        return {
            "name": place.get("name", location),
            "country": place.get("country", ""),
            "latitude": place["latitude"],
            "longitude": place["longitude"],
        }

    def get_forecast(self, latitude, longitude, days=3):
        """Fetch the hourly forecast for the given coordinates (raw JSON as a dictionary)."""
        data = self._get_json(
            FORECAST_URL,
            {
                "latitude": latitude,
                "longitude": longitude,
                # the hourly values we want
                "hourly": "temperature_2m,precipitation_probability,wind_speed_10m,uv_index,weather_code",
                "timezone": "auto",          # use the place's own time zone
                "forecast_days": days,       # today plus the next 2 days
            },
        )
        if data.get("error"):                # the API can report an error inside a 200 answer
            raise APIResponseError(data.get("reason", "The API reported an error."))
        return data