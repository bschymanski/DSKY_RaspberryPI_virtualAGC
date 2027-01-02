# Plays a recorded mission timeline on the DSKY. Needs no yaAGC.
# The timeline is a JSON file, see replay/apollo11.json. The player only calls
# the functions it is given, so it can be tested without the hardware.
import json
import os
import subprocess

def seconds(get):
    h, m, s = get.split(":")
    return int(h) * 3600 + int(m) * 60 + int(s)

# time since the replay began, as minutes and seconds
def clock(elapsed):
    return "%02d:%02d" % divmod(int(elapsed), 60)

def speaker(who, onboard):
    return who + (" (Bord)" if onboard else "")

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
        self.kind = data.get("kind", "descent")
        self.audio = data.get("audio")
        self.folder = os.path.dirname(os.path.abspath(path))
        self.tracks = {name: [(seconds(t), v) for t, v in points]
                       for name, points in data["tracks"].items()}
        self.text, self.lamp, self.compacty, self.vnblink = text, lamp, compacty, vnblink
        self.log = log
        self.start = seconds(self.events[0]["t"])
        # everything that was said: time, speaker, words, not sent to Earth
        self.voice = []
        if data.get("voice"):
            with open(os.path.join(self.folder, data["voice"])) as f:
                self.voice = [(seconds(t), who, words, onboard)
                              for t, who, words, onboard in json.load(f)]
        self.said = 0
        self.end = seconds(self.events[-1]["t"])
        self.next = 0
        self.state = {}
        # for the switch panel: master alarms so far and acknowledged ones,
        # whether the telemetry was lost, and the SCE switch (None = no panel)
        self.alarms = self.acked = 0
        self.struck = False
        self.sceSwitch = None
        self.shown = {}
        self.lastRegisters = None

    # Plays the recording that belongs to the timeline, in a process of its
    # own. Returns that process, or None if there is nothing to play.
    def sound(self, device, elapsed=0):
        if not self.audio:
            return None
        path = os.path.join(self.folder, self.audio["file"])
        if not os.path.exists(path):
            self.log("No sound, file is missing: " + path)
            return None
        # where in the recording the timeline begins
        skip = max(0, self.start + elapsed - seconds(self.audio["starts"]))
        try:
            # stdin belongs to the keyboard of the DSKY, ffmpeg must not read it
            return subprocess.Popen(
                ["ffmpeg", "-nostdin", "-loglevel", "error", "-ss", str(skip),
                 "-i", path, "-f", "alsa", device], stdin=subprocess.DEVNULL)
        except OSError as msg:
            self.log("No sound: " + str(msg))
            return None

    # What is being said at a moment: (text, lasts from, to), or None
    def spoken(self, now):
        said = [i for i, line in enumerate(self.voice) if line[0] <= now]
        if not said:
            return None
        t, who, words, onboard = self.voice[said[-1]]
        # several can speak within the same second, show them together
        text = "  ".join(speaker(w, o) + ": " + x for u, w, x, o in self.voice if u == t)
        later = [line[0] for line in self.voice[said[-1] + 1:]]
        return text, t, later[0] if later else t + 60

    # linear interpolation, None before the first known value
    def value(self, track, now):
        points = self.tracks.get(track)
        if not points or now < points[0][0]:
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
        if noun == "62" and self.state.get("prog") == "11":
            # ascent: velocity, altitude rate, altitude in tenths of nautical miles
            alt = self.value("alt", now)
            r = [number(self.value("vi", now)), number(hdot), number(tenth(alt))]
        elif noun == "62":    # time from ignition, minutes and seconds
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
            if event.get("telemetry") is False:
                self.struck = True
            if event.get("caution", {}).get("MASTER ALARM") or event.get("lamps", {}).get("PROG"):
                self.alarms += 1
            for name, on in event.get("lamps", {}).items():
                self.lamp(name, on)
            if "flash" in event:
                self.vnblink(1 if event["flash"] else 0)
            if "say" in event and not self.voice:
                self.log(clock(seconds(event["t"]) - self.start) + "  " + event["say"])
        while self.said < len(self.voice) and self.voice[self.said][0] <= now:
            t, who, words, onboard = self.voice[self.said]
            self.said += 1
            self.log(clock(t - self.start) + "  " + speaker(who, onboard) + ": " + words)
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
