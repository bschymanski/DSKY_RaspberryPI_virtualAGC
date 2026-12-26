# Fetches values from Home Assistant in the background, for the idle display.
# Settings are in ha.json, the long-lived access token is in the file ha_token
# next to it. Both are outside the repository.
import json
import os
import threading
import time
import urllib.request

from replay import number, BLANK

class HomeAssistant:
    def __init__(self, path, log=print):
        self.pages = []
        self.values = {}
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
            self.pages = config["pages"]
        except (OSError, ValueError, KeyError) as msg:
            log("Home Assistant display is off: " + str(msg))
            return
        threading.Thread(target=self.run, daemon=True).start()

    def fetch(self, entity):
        request = urllib.request.Request(self.url + "/api/states/" + entity,
                                         headers={"Authorization": "Bearer " + self.token})
        with urllib.request.urlopen(request, timeout=5) as response:
            return float(json.load(response)["state"])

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
