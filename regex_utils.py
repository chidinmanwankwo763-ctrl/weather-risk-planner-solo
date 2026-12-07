"""Regular expression helpers"""
import re
from datetime import datetime

def clean_location_name(text):
    """Cleans a location typed by the user. Example: 'lagOS!'  -> 'Lagos'."""
    if not text:
        return ""
    text = re.sub(r"[^A-Za-z\s'\-.,]", "", text)   # remove unwanted symbols
    text = re.sub(r"\s+", " ", text).strip()       # fix extra spaces
    return text.title()                            # capitalise each word

def validate_date(text):
    """Check that a date is real and in the format YYYY-MM-DD."""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text or ""):
        return False
    try:
        datetime.strptime(text, "%Y-%m-%d")        # rejects dates like 2026-13-45
    except ValueError:
        return False
    return True


def validate_time(text):
    """Check that a time is in 24-hour format HH:MM."""
    return bool(re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", text or ""))


def extract_numbers(text):
    """Pull all numbers out of text. Example: 'wind 12 km/h' -> [12.0]."""
    return [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", text or "")]