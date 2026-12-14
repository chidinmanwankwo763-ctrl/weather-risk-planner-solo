"""Uses the Gemini API to explain the weather risk in plain English."""

import os

from exceptions import APIResponseError, NetworkError

# Models to try, in order. If the first one fails, we try the next.
DEFAULT_MODELS = ["gemini-3.8-flash", "gemini-3.5-flash-lite"]


def offline_explanation(location, activity, forecast_summary, risk_result):
    """A basic explanation, used when there is no key or Gemini is unavailable."""
    return (
        f"For {activity} in {location} on {forecast_summary['date']}, the risk is "
        f"{risk_result['level']}. Expect {forecast_summary['conditions'].lower()} with "
        f"temperatures up to {forecast_summary['max_temperature']:.0f}\u00b0C, up to "
        f"{forecast_summary['max_rain_probability']:.0f}% chance of rain and winds up to "
        f"{forecast_summary['max_wind_speed']:.0f} km/h."
    )


class GeminiAdvisor:
    """Asks Gemini to explain whether an activity is a good idea."""

    def __init__(self, api_key, models=None):
        self.api_key = api_key                    # passed in, never written in the code
        env_model = os.getenv("GEMINI_MODEL")     # optional override from the .env file
        self.models = [env_model] if env_model else (models or DEFAULT_MODELS)

    def build_prompt(self, location, activity, forecast_summary, risk_result):
        """Write the instructions we send to Gemini, including the weather facts."""
        return (
            "You are a friendly weather safety assistant. In 4 to 5 short sentences of "
            "plain English, explain whether it is a good idea to do the activity below "
            "and why. Mention the main weather risk and one practical tip. Do not use "
            "markdown or bullet points.\n\n"
            f"Location: {location}\n"
            f"Activity: {activity}\n"
            f"Date: {forecast_summary['date']}\n"
            f"Conditions: {forecast_summary['conditions']}\n"
            f"Max temperature: {forecast_summary['max_temperature']:.0f} C\n"
            f"Max chance of rain: {forecast_summary['max_rain_probability']:.0f}%\n"
            f"Max wind speed: {forecast_summary['max_wind_speed']:.0f} km/h\n"
            f"Max UV index: {forecast_summary['max_uv_index']:.0f}\n"
            f"Calculated risk level: {risk_result['level']} ({risk_result['reason']})"
        )

    def explain(self, location, activity, forecast_summary, risk_result):
        """Call Gemini and return its explanation as text."""
        if not self.api_key:
            raise APIResponseError("No Gemini API key was provided.")
        try:
            from google import genai              # imported here so a missing package gives a clear error
        except ImportError:
            raise APIResponseError("The google-genai package is not installed.")

        prompt = self.build_prompt(location, activity, forecast_summary, risk_result)
        try:
            from google.genai import types
            # give up after 20 seconds instead of waiting forever (the value is in milliseconds)
            client = genai.Client(api_key=self.api_key,
                                  http_options=types.HttpOptions(timeout=20000))
        except Exception:
            client = genai.Client(api_key=self.api_key)

        last_error = None
        for model in self.models:                 # try each model until one answers
            try:
                response = client.models.generate_content(model=model, contents=prompt)
                text = (response.text or "").strip()
                if text:
                    return text
                last_error = APIResponseError("Gemini returned an empty answer.")
            except Exception as error:            # the library can raise many kinds of errors
                message = str(error).lower()
                if any(w in message for w in ("connect", "timeout", "timed out", "resolve", "network")):
                    raise NetworkError("Could not reach the Gemini API.")
                last_error = APIResponseError(f"Gemini error: {error}")
        raise last_error or APIResponseError("Gemini did not return an answer.")