"""Saves and loads data in a local JSON file."""

import json      #for reading and writing JSON files
import  os       #for working with folders and file paths
from datetime import datetime         #for timestamps

MAX_HISTORY  = 50     #keep only the last 50 searches


class StorageManager:
    """Handles hsitory, favourites and activity plans."""

    def __init__(self, data_dir="data"):
        self.data_dir= data_dir
        os.makedirs(self.data_dir, exist_ok=True)  #create the data folder if missing

    def _path(self,name):
        #build a path like data/history.json
        return os.path.join(self.data_dir, name)
    
    def _read(self,name):
        """Read a list from a JSON file. A missing or damaged file gives an empty list. """

        try:
            with open(self._path(name), "r", encoding="utf-8") as file: #'with' closes the file for us
                data = json.load(file)
            return data if isinstance(data,list) else []
        except (FileNotFoundError, json.JSONDecodeError):
            return []  #return an empty list if the file is missing or damaged

    def _write(self,name,data):
         with open(self._path(name), "w", encoding="utf-8") as file:      # "w" replaces the file
            json.dump(data, file, indent=2)                              # Python list -> text

    def save_search(self, location, activity, summary):
        """Save one weather search to the history file."""
        history = self._read("history.json")               # 1. load the old searches
        history.append({                                   # 2. add the new one
            "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "location": location,
            "activity": activity,
            "summary": summary,
        })
        self._write("history.json", history[-MAX_HISTORY:])  # 3. save the last 50 only

    def load_history(self):
        """Return the list of past searches (empty list if none)."""
        return self._read("history.json")

    def add_favourite(self, location):
        """Save a favourite location (no duplicates)."""
        favourites = self._read("favourites.json")
        if location not in favourites:                     # avoid saving the same place twice
            favourites.append(location)
            self._write("favourites.json", favourites)

    def remove_favourite(self, location):
        """Remove a favourite location."""
        # keep every favourite except the one being removed
        favourites = [f for f in self._read("favourites.json") if f != location]
        self._write("favourites.json", favourites)

    def load_favourites(self):
        """Return the list of favourite locations (empty list if none)."""
        return self._read("favourites.json")

    def save_plan(self, plan):
        """Save an activity plan (a dictionary)."""
        plans = self._read("plans.json")
        plan = dict(plan, saved_at=datetime.now().strftime("%Y-%m-%d %H:%M"))  # add a timestamp
        plans.append(plan)
        self._write("plans.json", plans)

    def load_plans(self):
        """Return the list of saved activity plans (empty list if none)."""
        return self._read("plans.json")
