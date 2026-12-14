"""Weather Risk & Outdoor Activity Planner: the Tkinter screen.

This file connects all the other modules together.
Run it with:  python app.py
"""

import os
import threading                       # lets the slow internet work run without freezing the window
import tkinter as tk
from datetime import date, timedelta
from tkinter import font as tkfont
from tkinter import messagebox, ttk
from tkinter.scrolledtext import ScrolledText

from dotenv import load_dotenv         # reads the Gemini key from the .env file

from ai_advisor import GeminiAdvisor, offline_explanation
from error_handler import get_friendly_message
from exceptions import WeatherPlannerError
from forecast import Forecast, describe_code
from recommendation_engine import RecommendationEngine
from regex_utils import clean_location_name, validate_date
from risk_analyzer import ActivityRiskAnalyzer
from storage import StorageManager
from weather_client import WeatherClient

load_dotenv()

# keep the saved data next to this file, whatever folder the app is started from
storage = StorageManager(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
ACTIVITIES = ActivityRiskAnalyzer.SUPPORTED_ACTIVITIES

# colours used to show each risk level
LEVEL_COLOURS = {"Safe": "#2e7d32", "Manageable": "#1565c0", "Risky": "#ef6c00", "Avoid": "#c62828"}


def run_check(location_text, activity, chosen_date):
    """Do the whole job: weather -> risk -> recommendations -> AI explanation.

    This is plain logic with no window code, so it can be tested on its own.
    """
    location = clean_location_name(location_text)           # regex: tidy what the user typed
    if not location:
        raise ValueError("Please enter a location.")
    if not validate_date(chosen_date):                      # regex: check the date format
        raise ValueError("That date is not valid.")

    client = WeatherClient()                                # Open-Meteo API
    place = client.get_coordinates(location)
    forecast = Forecast(client.get_forecast(place["latitude"], place["longitude"]))

    summary = forecast.summary(chosen_date)
    risk = ActivityRiskAnalyzer().analyze(forecast, activity, chosen_date)
    engine = RecommendationEngine()
    best = engine.best_time(forecast, activity, chosen_date)
    advice = engine.safety_advice(forecast, activity, risk["level"], chosen_date)
    checklist = engine.packing_checklist(forecast, activity, chosen_date)

    place_name = f"{place['name']}, {place['country']}" if place["country"] else place["name"]

    # Gemini API: if the key is missing or Gemini fails, fall back to a basic explanation
    api_key = os.getenv("GEMINI_API_KEY")
    ai_note = ""
    if not api_key:
        explanation = offline_explanation(place_name, activity, summary, risk)
        ai_note = "No Gemini API key found, so this is a basic explanation. Add GEMINI_API_KEY to your .env file."
    else:
        try:
            explanation = GeminiAdvisor(api_key).explain(place_name, activity, summary, risk)
        except WeatherPlannerError as error:
            explanation = offline_explanation(place_name, activity, summary, risk)
            ai_note = f"The AI explanation could not be loaded ({error}). Showing a basic one instead."

    # save this search to history.json
    storage.save_search(place_name, activity, {
        "date": chosen_date,
        "max_temperature": summary["max_temperature"],
        "max_rain_probability": summary["max_rain_probability"],
        "risk": risk["level"],
    })
    return {
        "place": place_name, "activity": activity, "date": chosen_date,
        "summary": summary, "risk": risk, "best": best, "advice": advice,
        "checklist": checklist, "explanation": explanation, "ai_note": ai_note,
        "hours": forecast.get_hours_for_date(chosen_date),
    }


class WeatherApp(tk.Tk):
    """The main window."""

    def __init__(self):
        super().__init__()
        self.title("Weather Risk & Outdoor Activity Planner")
        self.geometry("1000x720")
        self.minsize(820, 600)

        self.result = None            # the latest result, once we have one
        self._outcome = None          # filled in by the background thread

        self._build_widgets()
        self.refresh_lists()
        self.bind("<Return>", lambda event: self.on_check())   # Enter key = Check weather

    # ---------- building the window ----------
    def _build_widgets(self):
        base = tkfont.nametofont("TkDefaultFont")
        self.title_font = base.copy()
        self.title_font.configure(size=base.cget("size") + 8, weight="bold")
        self.bold_font = base.copy()
        self.bold_font.configure(weight="bold")

        ttk.Label(self, text="Weather Risk & Outdoor Activity Planner",
                  font=self.title_font).pack(anchor="w", padx=16, pady=(14, 2))
        ttk.Label(self, text="Enter a place and an activity to see if the weather is safe."
                  ).pack(anchor="w", padx=16)

        # ----- the input form -----
        form = ttk.Frame(self, padding=(16, 12))
        form.pack(fill="x")

        ttk.Label(form, text="Location").grid(row=0, column=0, sticky="w")
        ttk.Label(form, text="...or a favourite").grid(row=0, column=1, sticky="w", padx=(12, 0))
        ttk.Label(form, text="Activity").grid(row=0, column=2, sticky="w", padx=(12, 0))
        ttk.Label(form, text="Date").grid(row=0, column=3, sticky="w", padx=(12, 0))

        self.location_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.location_var, width=24).grid(row=1, column=0, sticky="we")

        self.favourite_box = ttk.Combobox(form, state="readonly", width=24)
        self.favourite_box.grid(row=1, column=1, sticky="we", padx=(12, 0))
        self.favourite_box.bind("<<ComboboxSelected>>", self.on_pick_favourite)

        self.activity_box = ttk.Combobox(form, state="readonly", width=16,
                                         values=[a.title() for a in ACTIVITIES])
        self.activity_box.current(0)
        self.activity_box.grid(row=1, column=2, sticky="we", padx=(12, 0))

        # the forecast covers today and the next two days
        days = [(date.today() + timedelta(days=i)).isoformat() for i in range(3)]
        self.date_box = ttk.Combobox(form, state="readonly", width=12, values=days)
        self.date_box.current(0)
        self.date_box.grid(row=1, column=3, sticky="we", padx=(12, 0))

        buttons = ttk.Frame(self, padding=(16, 0))
        buttons.pack(fill="x")
        self.check_button = ttk.Button(buttons, text="Check weather", command=self.on_check)
        self.check_button.pack(side="left")
        self.fav_button = ttk.Button(buttons, text="Save location to favourites",
                                     command=self.on_save_favourite, state="disabled")
        self.fav_button.pack(side="left", padx=8)
        self.plan_button = ttk.Button(buttons, text="Save this activity plan",
                                      command=self.on_save_plan, state="disabled")
        self.plan_button.pack(side="left")

        self.status_var = tk.StringVar(value="Ready.")
        ttk.Label(self, textvariable=self.status_var, padding=(16, 6)).pack(anchor="w")

        # ----- the tabs -----
        tabs = ttk.Notebook(self)
        tabs.pack(fill="both", expand=True, padx=16, pady=(0, 14))

        # tab 1: the result
        result_tab = ttk.Frame(tabs)
        tabs.add(result_tab, text="Result")
        self.result_text = ScrolledText(result_tab, wrap="word", state="disabled", padx=12, pady=10, font=base)
        self.result_text.pack(fill="both", expand=True)
        self.result_text.tag_configure("title", font=self.title_font)
        self.result_text.tag_configure("heading", font=self.bold_font, spacing1=10)
        for level, colour in LEVEL_COLOURS.items():          # one coloured tag per risk level
            self.result_text.tag_configure(level, background=colour, foreground="white",
                                           font=self.bold_font)
        self.result_text.tag_configure("note", foreground="#666666")

        # tab 2: hour by hour
        hours_tab = ttk.Frame(tabs)
        tabs.add(hours_tab, text="Hour by hour")
        columns = ("Time", "Temperature (C)", "Rain chance (%)", "Wind (km/h)", "UV", "Conditions")
        self.hours_table = ttk.Treeview(hours_tab, columns=columns, show="headings")
        for column in columns:
            self.hours_table.heading(column, text=column)
            self.hours_table.column(column, width=130, anchor="w")
        self.hours_table.pack(fill="both", expand=True)

        # tab 3: favourites and plans
        fav_tab = ttk.Frame(tabs, padding=10)
        tabs.add(fav_tab, text="Favourites and plans")
        left = ttk.Frame(fav_tab)
        left.pack(side="left", fill="y")
        ttk.Label(left, text="Favourite locations", font=self.bold_font).pack(anchor="w")
        self.fav_list = tk.Listbox(left, width=32, height=14, exportselection=False)
        self.fav_list.pack(pady=6)
        ttk.Button(left, text="Remove selected", command=self.on_remove_favourite).pack(anchor="w")
        right = ttk.Frame(fav_tab)
        right.pack(side="left", fill="both", expand=True, padx=(16, 0))
        ttk.Label(right, text="Saved activity plans", font=self.bold_font).pack(anchor="w")
        self.plans_text = ScrolledText(right, wrap="word", state="disabled", height=14, font=base)
        self.plans_text.pack(fill="both", expand=True, pady=6)

        # tab 4: history
        history_tab = ttk.Frame(tabs)
        tabs.add(history_tab, text="History")
        history_columns = ("Searched at", "Location", "Activity", "Date", "Max temp (C)",
                           "Rain chance (%)", "Risk")
        self.history_table = ttk.Treeview(history_tab, columns=history_columns, show="headings")
        for column in history_columns:
            self.history_table.heading(column, text=column)
            self.history_table.column(column, width=120, anchor="w")
        self.history_table.pack(fill="both", expand=True)

    # ---------- checking the weather ----------
    def on_check(self):
        """Start a check. The slow part runs in a background thread so the window stays responsive."""
        if str(self.check_button.cget("state")) == "disabled":
            return                                           # a check is already running
        location = self.location_var.get()
        activity = self.activity_box.get().lower()
        chosen_date = self.date_box.get()

        self.status_var.set("Checking the weather... this can take a few seconds.")
        self.check_button.config(state="disabled")
        self._outcome = None
        threading.Thread(target=self._worker, args=(location, activity, chosen_date),
                         daemon=True).start()
        self.after(100, self._poll)                          # look for the answer in 0.1 seconds

    def _worker(self, location, activity, chosen_date):
        """Runs in the background thread: does the work and stores the outcome."""
        try:
            self._outcome = ("ok", run_check(location, activity, chosen_date))
        except Exception as error:                           # nothing should vanish silently
            self._outcome = ("error", error)

    def _poll(self):
        """Runs in the main thread: waits for the worker, then shows the answer."""
        if self._outcome is None:
            self.after(100, self._poll)                      # not ready yet, look again
            return
        kind, value = self._outcome
        self._outcome = None
        self.check_button.config(state="normal")

        if kind == "ok":
            self.result = value
            self.show_result(value)
            self.fav_button.config(state="normal")
            self.plan_button.config(state="normal")
            self.status_var.set(f"Done: {value['place']}.")
            self.refresh_lists()
        else:
            self.status_var.set("Could not check the weather.")
            messagebox.showerror("Could not check the weather", get_friendly_message(value))

    # ---------- showing results ----------
    def show_result(self, result):
        summary, risk = result["summary"], result["risk"]
        text = self.result_text
        text.config(state="normal")                          # unlock so we can write
        text.delete("1.0", "end")

        text.insert("end", f"{result['activity'].title()} in {result['place']} on {result['date']}\n", "title")
        text.insert("end", f"  {risk['level'].upper()}  ", risk["level"])
        text.insert("end", f"   {risk['reason']}\n")

        text.insert("end", "\nWeather\n", "heading")
        text.insert("end", f"Conditions: {summary['conditions']}\n"
                           f"Max temperature: {summary['max_temperature']:.0f} C\n"
                           f"Chance of rain: {summary['max_rain_probability']:.0f} %\n"
                           f"Wind: up to {summary['max_wind_speed']:.0f} km/h\n"
                           f"UV index: {summary['max_uv_index']:.0f}\n")

        text.insert("end", "\nBest time of day\n", "heading")
        text.insert("end", f"{result['best']['time']}\n{result['best']['reason']}\n")

        text.insert("end", "\nSafety advice\n", "heading")
        for line in result["advice"]:
            text.insert("end", f"\u2022 {line}\n")

        text.insert("end", "\nPacking checklist\n", "heading")
        for item in result["checklist"]:
            text.insert("end", f"[ ] {item}\n")

        text.insert("end", "\nAI explanation\n", "heading")
        text.insert("end", result["explanation"] + "\n")
        if result["ai_note"]:
            text.insert("end", result["ai_note"] + "\n", "note")

        text.config(state="disabled")                        # lock it again (read only)

        # fill the hour-by-hour table
        self._clear_table(self.hours_table)
        for hour in result["hours"]:
            self.hours_table.insert("", "end", values=(
                hour["time"][11:16], f"{hour['temperature']:.1f}", hour["rain_probability"],
                f"{hour['wind_speed']:.0f}", f"{hour['uv_index']:.0f}",
                describe_code(hour["weather_code"])))

    # ---------- favourites, plans and history ----------
    def on_save_favourite(self):
        if self.result:
            storage.add_favourite(self.result["place"])
            self.status_var.set(f"Saved {self.result['place']} to favourites.")
            self.refresh_lists()

    def on_save_plan(self):
        if self.result:
            r = self.result
            storage.save_plan({"location": r["place"], "activity": r["activity"], "date": r["date"],
                               "risk": r["risk"]["level"], "best_time": r["best"]["time"],
                               "checklist": r["checklist"]})
            self.status_var.set("Plan saved.")
            self.refresh_lists()

    def on_remove_favourite(self):
        selection = self.fav_list.curselection()             # which row is selected
        if selection:
            storage.remove_favourite(self.fav_list.get(selection[0]))
            self.refresh_lists()

    def on_pick_favourite(self, event=None):
        self.location_var.set(self.favourite_box.get())      # copy the favourite into the box

    def refresh_lists(self):
        """Reload the favourites, plans and history from the JSON files."""
        favourites = storage.load_favourites()
        self.favourite_box.config(values=favourites)
        self.fav_list.delete(0, "end")
        for fav in favourites:
            self.fav_list.insert("end", fav)

        plans = storage.load_plans()
        lines = [f"{p['activity'].title()} in {p['location']} on {p['date']}: {p['risk']} "
                 f"(best time {p['best_time']})" for p in reversed(plans)]
        self._set_text(self.plans_text, "\n".join(lines) or "No saved plans yet.")

        self._clear_table(self.history_table)
        for h in reversed(storage.load_history()):
            s = h.get("summary", {})
            self.history_table.insert("", "end", values=(
                h.get("time", ""), h.get("location", ""), h.get("activity", "").title(),
                s.get("date", ""), s.get("max_temperature", ""),
                s.get("max_rain_probability", ""), s.get("risk", "")))

    # ---------- small helpers ----------
    @staticmethod
    def _clear_table(table):
        for row in table.get_children():
            table.delete(row)

    @staticmethod
    def _set_text(widget, content):
        widget.config(state="normal")
        widget.delete("1.0", "end")
        widget.insert("end", content)
        widget.config(state="disabled")


if __name__ == "__main__":
    WeatherApp().mainloop()                                  # open the window and wait for clicks