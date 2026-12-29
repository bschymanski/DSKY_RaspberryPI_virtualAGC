# Fetches values from Home Assistant in the background, for the idle display.
# Settings are in ha.json, the long-lived access token is in the file ha_token
# next to it. Both are outside the repository.
import json
import os
import threading
import time
import urllib.request

from replay import number, BLANK

# decimal places by unit, all others get one; "digits" in ha.json overrides it
DIGITS = {"%": 0, "ppm": 0, "hPa": 0}

class HomeAssistant:
    def __init__(self, path, log=print):
        self.pages = []
        self.titles = []
        self.values = {}
        self.units = {}
        self.fetched = 0
        self.log = log
        self.lastError = None
        try:
            with open(path) as f:
                config = json.load(f)
            with open(os.path.join(os.path.dirname(path), "ha_token")) as f:
                self.token = f.read().strip()
            self.url = config["url"].rstrip("/")
            self.every = config.get("every", 60)
            self.show = config.get("show", 10)
            self.titles = config.get("titles", [])
            self.pages = config["pages"]
        except (OSError, ValueError, KeyError) as msg:
            log("Home Assistant display is off: " + str(msg))
            return
        threading.Thread(target=self.run, daemon=True).start()

    def fetch(self, entity):
        request = urllib.request.Request(self.url + "/api/states/" + entity,
                                         headers={"Authorization": "Bearer " + self.token})
        with urllib.request.urlopen(request, timeout=5) as response:
            data = json.load(response)
        self.units[entity] = data.get("attributes", {}).get("unit_of_measurement", "")
        return float(data["state"])

    def run(self):
        while True:
            error = None
            for item in [item for page in self.pages for item in page]:
                try:
                    self.values[item["entity"]] = self.fetch(item["entity"])
                    self.fetched = time.time()
                except (OSError, ValueError, KeyError) as msg:
                    self.values.pop(item["entity"], None)
                    error = item["entity"] + ": " + str(msg)
            if error and error != self.lastError:
                self.log("Home Assistant: " + error)
            self.lastError = error
            time.sleep(30)

    # The values for the second display, one group for each page:
    # [(title, [(label, value, unit)])]
    def groups(self, now):
        if now - self.fetched > 300:
            return []
        groups = []
        for i, page in enumerate(self.pages):
            rows = []
            for item in page:
                entity = item["entity"]
                value = self.values.get(entity)
                unit = self.units.get(entity) or ""
                digits = item.get("digits", DIGITS.get(unit, 1))
                rows.append((item.get("label") or entity.split(".")[-1],
                             "--" if value is None else "%.*f" % (digits, value), unit))
            groups.append((self.titles[i] if i < len(self.titles) else "", rows))
        return groups

    # The page to show at this moment as (page number, 18 characters for
    # R1 to R3), or None while the clock is to be shown.
    def page(self, now):
        if not self.pages or now - self.fetched > 300:
            return None
        cycle, position = divmod(now, self.every)
        if position < self.every - self.show:
            return None
        index = int(cycle) % len(self.pages)
        registers = ""
        for item in (self.pages[index] + [None] * 3)[:3]:
            value = self.values.get(item["entity"]) if item else None
            registers += BLANK if value is None else number(value * item.get("scale", 1))
        if not registers.strip():
            return None
        return index + 1, registers
