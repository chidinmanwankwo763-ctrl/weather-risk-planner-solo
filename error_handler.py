"""Turns exceptions into friendly messages"""

from exceptions import(
    InvalidLocationError,
    MissingDataError,
    NetworkError,
    APIResponseError,
)
def get_friendly_message(error):
    """Returns a short, user-friendly message for the given exception."""
    if isinstance(error, InvalidLocationError):
        return "We could not find that location. Please check the spelling and try again."
    if isinstance(error, NetworkError):
        return "Could not connect to the internet. Please check your connection and try again."
    if isinstance(error, MissingDataError):
            return "The weather data for that date or place is incomplete. Try another date."
    if isinstance(error, APIResponseError):
        return "The weather service returned a bad response. Please try again later."
    if isinstance(error, ValueError):
        return str(error)
    return "Something went wrong. Please try again later."
    