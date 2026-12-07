"""Custom exceptions for the Weather risk and outdoor activity planner """

class WeatherPlannerError(Exception):
    """Base class for exceptions in the Weather Planner."""

class InvalidLocationError(WeatherPlannerError):
    """Raised when a location cannot be found or is invalid."""

class MissingDataError(WeatherPlannerError):
    """Raised when expected weather data is missing or incomplete."""

class NetworkError(WeatherPlannerError):
    """Raised when there is no internet connection"""

class APIResponseError(WeatherPlannerError):
    """Raised when an API returns an error or bad response"""

