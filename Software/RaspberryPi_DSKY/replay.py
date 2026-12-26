# Plays a recorded mission timeline on the DSKY. Needs no yaAGC.
# The timeline is a JSON file, see replay/apollo11.json. The player only calls
# the functions it is given, so it can be tested without the hardware.
import json

def seconds(get):
    h, m, s = get.split(":")
    return int(h) * 3600 + int(m) * 60 + int(s)

REGISTERS = ["R%d_%d" % (r, d) for r in (1, 2, 3) for d in range(1, 7)]
BLANK = " " * 6

def number(value):
    # sign and five digits, as the DSKY shows it
    if value is None:
        return BLANK
    return ("-" if value < 0 else "+") + "%05d" % min(abs(int(round(value))), 99999)

class Replay:
    def __init__(self, path, text, lamp, compacty, vnblink, log=print):
        with open(path) as f:
            data = json.load(f)
        self.events = data["events"]
        self.tracks = {name: [(seconds(t), v) for t, v in points]
                       for name, points in data["tracks"].items()}
        self.text, self.lamp, self.compacty, self.vnblink = text, lamp, compacty, vnblink
        self.log = log
        self.start = seconds(self.events[0]["t"])
        self.end = seconds(self.events[-1]["t"])
        self.next = 0
        self.state = {}
        self.shown = {}
        self.lastRegisters = None

    # linear interpolation, None before the first known value
    def value(self, track, now):
        points = self.tracks[track]
        if now < points[0][0]:
            return None
        for (t0, v0), (t1, v1) in zip(points, points[1:]):
            if now < t1:
                return v0 + (v1 - v0) * (now - t0) / (t1 - t0)
        return points[-1][1]

    def registers(self, now):
        noun = self.state.get("noun")
        h = self.value("h", now)
        hdot = self.value("hdot", now)
        tenth = lambda v: None if v is None else v * 10
        r = [BLANK, BLANK, BLANK]
        if noun == "62":      # time from ignition, minutes and seconds
            left = max(0, int(seconds(self.state["tig"]) - now))
            r[1] = "-%02d %02d" % (left // 60, left % 60)
        elif noun == "63":    # velocity (no source), altitude rate, altitude
            r[1], r[2] = number(tenth(hdot)), number(h)
        elif noun == "64":    # seconds (no source) and LPD angle, rate, altitude
            lpd = self.state.get("lpd")
            r[0] = BLANK if lpd is None else "    %02d" % lpd
            r[1], r[2] = number(tenth(hdot)), number(h)
        elif noun == "60":    # forward velocity, rate, altitude
            r = [number(tenth(self.value("fwd", now))), number(tenth(hdot)), number(h)]
        elif noun == "09" and self.state.get("alarm"):
            r[0] = " 0" + self.state["alarm"]
        return "".join(r)

    def write(self, field, value):
        if self.shown.get(field) != value:
            self.shown[field] = value
            self.text(field, value)

    # elapsed: seconds since the replay began. Returns False once it is over.
    def tick(self, elapsed):
        now = self.start + elapsed
        changed = False
        while self.next < len(self.events) and seconds(self.events[self.next]["t"]) <= now:
            event = self.events[self.next]
            self.next += 1
            changed = True
            self.state.update(event)
            for name, on in event.get("lamps", {}).items():
                self.lamp(name, on)
            if "flash" in event:
                self.vnblink(1 if event["flash"] else 0)
            if "say" in event:
                self.log(event["t"] + "  " + event["say"])
        for field, key in (("PROG", "prog"), ("VERB", "verb"), ("NOUN", "noun")):
            value = self.state.get(key, "  ")
            self.write(field + "1", value[0])
            self.write(field + "2", value[1])
        # like a monitor verb, the numbers change only every other second
        if changed or self.lastRegisters is None or now - self.lastRegisters >= 2:
            self.lastRegisters = now
            for field, char in zip(REGISTERS, self.registers(now)):
                self.write(field, char)
        acty = "1" if now < self.end - 20 and now % 2 < 0.3 else "0"
        if self.shown.get("acty") != acty:
            self.shown["acty"] = acty
            self.compacty(acty)
        return now < self.end
