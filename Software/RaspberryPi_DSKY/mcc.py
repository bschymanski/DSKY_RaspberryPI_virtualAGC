# A second Nextion display in the style of the Mission Control consoles.
# It hangs on a USB serial adapter. The lamps are lettered with the Gorton font,
# for which the display needs a TFT file with hardware/nextion/fonts/gorton24.zi,
# gorton24b.zi and gorton64.zi as fonts 0, 1 and 2 (portrait, iso-8859-1).
# Everything else is drawn with lines. A thread does the drawing, so the DSKY
# never waits for it. "python3 mcc.py" shows a demo.
import random
import threading
import time

import serial

PORT = "/dev/serial/by-id/usb-1a86_USB2.0-Serial-if00-port0"
BAUDS = (921600, 115200)    # the fastest first, the second if it fails
# Percent, done with darker colors. The backlight has to stay at 100: when it is
# dimmed with "dim", the display misses most of the commands on this wiring.
BRIGHTNESS = 40
END = b"\xff\xff\xff"
GORTON_BOLD = 1             # font number on the display, 24 pixels high

def rgb(r, g, b):
    r, g, b = (round(c * (BRIGHTNESS / 100) ** (1 / 2.2)) for c in (r, g, b))
    return (r >> 3) << 11 | (g >> 2) << 5 | b >> 3

BLACK = 0
TEXT = rgb(215, 235, 255)     # bluish white of the projection tubes
DIM = rgb(105, 130, 160)
GRID = rgb(45, 65, 90)
AMBER = rgb(255, 176, 0)

# Stroke lettering on a grid 4 wide and 6 high. Each word is one polyline,
# each pair of digits a point.
GLYPHS = {
    "A": "0602204246 0343",
    "B": "00303142330333 3344453606 0006", "C": "4130100105163645",
    "D": "00204244260600", "E": "40000646 0333", "F": "400006 0333",
    "G": "41301001051636454323", "H": "0006 4046 0343", "I": "1030 2026 1636",
    "J": "40453616 0504", "K": "0006 400346", "L": "000646", "M": "0600234046",
    "N": "06004640", "O": "103041453616050110", "P": "06003041423303",
    "Q": "103041453616050110 2446", "R": "06003041423303 2346",
    "S": "413010010213334445361605", "T": "0040 2026", "U": "000516364540",
    "V": "002640", "W": "0016233640", "X": "0046 4006", "Y": "002340 2326",
    "Z": "00400646",
    "0": "103041453616050110", "1": "112026 1636", "2": "01103041420646",
    "3": "0110304142334445361605 1333", "4": "36300444", "5": "400003334445361605",
    "6": "3010010516364544331304", "7": "004016",
    "8": "103041423313020110 1304051636454433", "9": "4333120110304145361605",
    "+": "2125 0343", "-": "0343", ".": "2526", ",": "2517", ":": "2122 2425",
    "'": "2021", "!": "2024 2526", "?": "011030414223 2324 2526", "/": "0640",
    "%": "0640 0010110100 3545463635", "(": "30212536", ")": "10212516",
    "_": "0646", "=": "0242 0444", "°": "103041321201 10", ">": "000000 011304",
    " ": "",
}
GLYPHS["°"] = "1021120110"
GLYPHS[">"] = "114315"

def strokes(char):
    for word in GLYPHS.get(char, GLYPHS["?"]).split():
        yield [(int(word[i]), int(word[i + 1])) for i in range(0, len(word), 2)]

def plain(text):
    for old, new in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss"), ("...", "."), ("_", " ")):
        text = text.replace(old, new).replace(old.upper(), new)
    return text.upper()

def width(text, w, gap):
    return max(0, len(text) * (w + gap) - gap)

class Panel:
    def __init__(self, port, speed):
        self.ser = serial.Serial(port, 9600, timeout=0.5)
        self.pending = 0
        # the display keeps a changed speed until it is switched off
        for baud in BAUDS + (9600,):
            self.ser.baudrate = baud
            self.raw("")
            time.sleep(0.1)
            self.ser.reset_input_buffer()
            self.raw("connect")
            if b"comok" in self.ser.read_until(END):
                break
        else:
            self.ser.close()
            raise OSError("display does not answer")
        self.raw("baud=%d" % speed)
        self.ser.flush()
        time.sleep(0.2)
        self.ser.baudrate = speed
        self.raw("")
        self.raw("bkcmd=0")
        self.raw("thsp=0")
        self.sync()

    def raw(self, command):
        data = command.encode("ascii") + END
        self.ser.write(data)
        self.pending += len(data)

    # wait until the display has caught up, its input buffer holds 1024 bytes
    def sync(self):
        self.ser.reset_input_buffer()
        self.raw("get dp")
        if not self.ser.read_until(END).endswith(END):
            raise OSError("display stopped answering")
        self.pending = 0

    def send(self, command):
        self.raw(command)
        if self.pending > 700:
            self.sync()

    def fill(self, x, y, w, h, color=BLACK):
        self.send("fill %d,%d,%d,%d,%d" % (x, y, w, h, color))

    def line(self, x0, y0, x1, y1, color=GRID):
        self.send("line %d,%d,%d,%d,%d" % (x0, y0, x1, y1, color))

    def glyph(self, x, y, char, w, h, color, bold):
        commands = []
        for points in strokes(char):
            p = [(x + round(px * w / 4), y + round(py * h / 6)) for px, py in points]
            for (x0, y0), (x1, y1) in zip(p, p[1:]):
                for d in ((0, 1) if bold else (0,)):
                    commands.append("line %d,%d,%d,%d,%d" % (x0 + d, y0, x1 + d, y1, color))
        return commands

    def text(self, x, y, text, w=7, h=12, color=TEXT, gap=2, bold=False):
        for char in plain(text):
            for command in self.glyph(x, y, char, w, h, color, bold):
                self.send(command)
            x += w + gap

    # Clears one character and draws the new one. The display holds the commands
    # back until all of them are there, so the empty cell is hardly seen.
    def cell(self, x, y, char, w, h, color, bold):
        commands = ["fill %d,%d,%d,%d,%d" % (x, y, w + 2, h + h // 6 + 2, BLACK)]
        commands += self.glyph(x, y, char, w, h, color, bold)
        if self.pending + sum(len(c) + 3 for c in commands) > 900:
            self.sync()
        for command in ["com_stop"] + commands + ["com_star"]:
            self.raw(command)

def wrap(text, length, lines):
    result = [""]
    for word in text.split():
        if result[-1] and len(result[-1]) + 1 + len(word) > length:
            result.append("")
        result[-1] = (result[-1] + " " + word).strip()[:length]
    return (result + [""] * lines)[:lines]

# Four lines of a text. A longer one is shown in parts, one after the other,
# told is the share of its time which has passed (0 to 1).
def page(text, told):
    lines = wrap(text, 29, 100)
    while lines and not lines[-1]:
        lines.pop()
    pages = max(1, (len(lines) + 3) // 4)
    first = 4 * min(pages - 1, int(told * pages))
    return (lines[first:first + 4] + [""] * 4)[:4]

PHASES = {"63": "BRAKING PHASE", "64": "APPROACH PHASE", "66": "LANDING PHASE",
          "68": "TOUCHDOWN"}

# The lamps from top to bottom, first the left column. Two are unused.
LAMPS = ("UPLINK ACTY", "NO ATT", "STBY", "KEY REL", "OPR ERR", "", "",
         "TEMP", "GIMBAL LOCK", "PROG", "RESTART", "TRACKER", "ALT", "VEL")
LAMP_COLORS = {None: rgb(36, 38, 40), "white": rgb(255, 245, 225), "yellow": rgb(255, 190, 40)}
LAMP_LETTERS = rgb(120, 125, 125)

# The display stands upright, 272 wide and 480 high.
# plot area of the descent profile
PX, PY, PW, PH = 40, 256, 224, 98

class MissionControl:
    def __init__(self, port=PORT, log=print):
        self.port, self.log = port, log
        self.data = {"screen": "clock", "groups": []}
        threading.Thread(target=self.run, daemon=True).start()

    # data: {"screen": "clock", "groups": [(title, [(label, value, unit)])]}
    #       {"screen": "lamps", "lamps": [None, "white" or "yellow" for each of LAMPS]}
    #       {"screen": "mission", ...}, see mission()
    def show(self, data):
        self.data = data

    def run(self):
        lastError = None
        speed = BAUDS[0]
        while True:
            try:
                self.panel = Panel(self.port, speed)
                self.log("Mission Control display: connected at %d baud" % speed)
                lastError = None
                screen = None
                while True:
                    data = self.data
                    if data["screen"] != screen:
                        screen = data["screen"]
                        self.drawn = {}
                        self.flown = None
                        self.panel.send("cls %d" % BLACK)
                        getattr(self, screen + "Frame")(data)
                    getattr(self, screen)(data)
                    self.panel.sync()
                    time.sleep(0.1)
            except (OSError, serial.SerialException) as msg:
                if str(msg) != lastError:
                    self.log("Mission Control display: " + str(msg))
                    lastError = str(msg)
                    speed = BAUDS[-1]
                time.sleep(5)

    # redraws only the characters of a field which have changed
    def field(self, x, y, fieldWidth, text, w=7, h=12, color=TEXT, gap=2, bold=False, right=False):
        text = plain(text)
        left = x - width(text, w, gap) if right else x
        cells = {left + i * (w + gap): (char, color) for i, char in enumerate(text)}
        old = self.drawn.get((x, y), {})
        self.drawn[(x, y)] = cells
        for at in old:
            if at not in cells:
                self.panel.cell(at, y, " ", w, h, color, bold)
        for at, value in cells.items():
            if old.get(at, (" ", color)) != value:
                self.panel.cell(at, y, value[0], w, h, color, bold)

    def header(self, title, station):
        p = self.panel
        p.text(6, 5, title, bold=True)
        p.text(6, 22, station, color=DIM)
        p.line(0, 39, 271, 39, DIM)

    # ---- idle: clock and the values of the house ----
    def clockFrame(self, data):
        self.layout = None
        self.header("MANNED SPACECRAFT CENTER", "HOUSTON")
        self.panel.text(14, 47, "LOCAL TIME", color=DIM)
        self.panel.line(0, 142, 271, 142, DIM)
        self.panel.text(6, 150, "HOUSE SYSTEMS TELEMETRY", color=DIM)
        self.panel.line(0, 168, 271, 168)

    def clock(self, data):
        self.field(14, 64, 242, time.strftime("%H:%M:%S"), w=24, h=38, gap=7, bold=True)
        self.field(44, 113, 190, time.strftime("%d.%m.%Y"), w=14, h=20, gap=5)
        groups = data["groups"]
        # titles, names and units are drawn once, until there are others
        layout = [(title, [(label, unit) for label, _, unit in rows]) for title, rows in groups]
        if layout != self.layout:
            self.layout = layout
            self.houseFrame(layout)
        for y, (_, value, _) in zip(self.rowsAt, [row for _, rows in groups for row in rows]):
            w, h, gap = self.valueSize
            self.field(226, y, 120, value, w=w, h=h, gap=gap, bold=True, right=True)

    def houseFrame(self, layout):
        p = self.panel
        p.fill(0, 169, 272, 311)
        self.drawn = {at: cells for at, cells in self.drawn.items() if at[1] < 169}
        self.rowsAt = []
        if not layout:
            p.text(6, 180, "NO DATA", color=AMBER)
            return
        count = sum(len(rows) for _, rows in layout)
        height = max(22, min(40, (308 - 30 * len(layout)) // max(1, count)))
        # many values: smaller digits, so that up to 11 fit in two groups
        self.valueSize = (14, 22, 5) if height >= 28 else (10, 16, 4)
        h = self.valueSize[1]
        y = 170
        for title, rows in layout:
            p.text(6, y + 9, title, gap=3, color=AMBER)
            p.line(14 + width(plain(title), 7, 3), y + 15, 271, y + 15)
            y += 30
            for label, unit in rows:
                if y + h + 4 > 480:
                    return
                p.text(6, y + h - 12, label, color=DIM)
                p.text(236, y + h - 12, unit, color=DIM)
                self.rowsAt.append(y)
                y += height

    # ---- the status lamps of the DSKY ----
    def lampsFrame(self, data):
        pass

    def lamps(self, data):
        for i, name in enumerate(LAMPS):
            color = data["lamps"][i]
            if self.drawn.get(i, "") == color:
                continue
            self.drawn[i] = color
            x, y = 6 + 133 * (i // 7), 5 + 68 * (i % 7)
            self.panel.fill(x, y, 127, 62, LAMP_COLORS[color])
            lines = name.split()
            top = y + (62 - 26 * len(lines)) // 2
            for k, line in enumerate(lines):
                self.panel.send('xstr %d,%d,127,24,%d,%d,%d,1,1,1,"%s"' % (
                    x, top + 26 * k, GORTON_BOLD, BLACK if color else LAMP_LETTERS,
                    LAMP_COLORS[color], line))

    # ---- launch replay, only the DSI display shows all of it ----
    def ascentFrame(self, data):
        self.header(data["title"], "BOOSTER / EECOM")

    def ascent(self, data):
        self.field(6, 62, 250, data["get"], w=18, h=26, gap=6, bold=True)
        self.field(6, 110, 260, data["status"][:29], color=AMBER)

    # ---- mission replay ----
    # data: title, label, get, prog, verb, noun, alt, rate, fwd (text), say, told, alarm,
    #       lamps (names), profile [(seconds, feet)], start, end, now (seconds)
    def point(self, data, t, feet):
        span = data["end"] - data["start"]
        return (PX + round((t - data["start"]) / span * PW),
                PY + PH - round(feet / 50000 * PH))

    def missionFrame(self, data):
        p = self.panel
        self.header(data["title"], "GUIDO / FIDO")
        p.text(6, 46, data["label"], color=DIM)
        p.line(0, 96, 271, 96, DIM)
        for x, name in ((24, "PROG"), (116, "VERB"), (208, "NOUN")):
            p.text(x, 103, name, color=DIM)
        p.line(0, 150, 271, 150, DIM)
        for i, name in enumerate(("ALTITUDE FT", "ALT RATE FPS", "FWD VEL FPS")):
            p.text(6, 163 + 30 * i, name, color=DIM)
        p.line(0, 246, 271, 246, DIM)
        # profile: scales, grid and the planned path, dim
        for feet in (0, 10000, 20000, 30000, 40000, 50000):
            y = PY + PH - round(feet / 50000 * PH)
            p.line(PX, y, PX + PW, y)
            if feet % 20000 == 10000:
                p.text(PX - 30, y - 4, "%dK" % (feet // 1000), w=5, h=8, color=DIM)
        for i in range(5):
            x = PX + PW * i // 4
            p.line(x, PY, x, PY + PH)
        points = [self.point(data, t, feet) for t, feet in data["profile"]]
        for a, b in zip(points, points[1:]):
            p.line(a[0], a[1], b[0], b[1], DIM)
        p.line(0, 362, 271, 362, DIM)
        p.line(0, 444, 271, 444)

    def mission(self, data):
        self.field(6, 62, 250, data["get"], w=18, h=26, gap=6, bold=True)
        for x, key in ((24, "prog"), (116, "verb"), (208, "noun")):
            self.field(x, 119, 40, data[key], w=15, h=24, gap=5, bold=True)
        for i, key in enumerate(("alt", "rate", "fwd")):
            self.field(264, 157 + 30 * i, 130, data[key], w=15, h=22, gap=6, bold=True, right=True)
        # the path flown so far, bright
        now = data["now"]
        since = data["start"] if self.flown is None else self.flown
        if now - since >= 2 or (self.flown is None and now > since):
            times = [since] + [t for t, _ in data["profile"] if since < t < now] + [now]
            points = [self.point(data, t, altitude(data["profile"], t)) for t in times]
            for a, b in zip(points, points[1:]):
                self.panel.line(a[0], a[1], b[0], b[1], TEXT)
                self.panel.line(a[0], a[1] + 1, b[0], b[1] + 1, TEXT)
            self.flown = now
        for i, line in enumerate(page(plain(data["say"]), data["told"])):
            self.field(6, 370 + 18 * i, 262, line)
        if data["alarm"]:
            status, color = "--- PROGRAM ALARM " + data["alarm"] + " ---", AMBER
        else:
            status, color = PHASES.get(data["prog"], ""), DIM
        self.field(6, 447, 260, status, color=color, bold=bool(data["alarm"]))
        lamps = " ".join(name + " LT" for name in data["lamps"])
        self.field(6, 463, 260, lamps, color=AMBER)

def altitude(profile, now):
    for (t0, v0), (t1, v1) in zip(profile, profile[1:]):
        if t0 <= now < t1:
            return v0 + (v1 - v0) * (now - t0) / (t1 - t0)
    return profile[0][1] if now < profile[0][0] else profile[-1][1]

# The picture of the mission screen at a moment of a Replay.
def mission(replay, elapsed, getText, missionTime=False):
    if replay.kind == "ascent":
        return ascent(replay, elapsed)
    now = min(replay.start + elapsed, replay.end)
    state, lamps = replay.state, {}
    for event in replay.events[:replay.next]:
        lamps.update(event.get("lamps", {}))
    def value(track):
        v = replay.value(track, now)
        return "-----" if v is None else "%d" % round(v)
    landed = state.get("prog") == "68"
    say, told = state.get("say", ""), 0
    spoken = replay.spoken(replay.start + elapsed)
    if spoken:
        say, since, until = spoken
        # no part stays longer than a few seconds after a pause began
        told = (replay.start + elapsed - since) / max(1, min(until - since, 15))
    return {"screen": "mission", "title": "APOLLO 11  LM DESCENT",
            "label": "GET" if missionTime else "ZEIT SEIT START",
            "get": getText(now) if missionTime else "%02d:%02d" % divmod(int(elapsed), 60),
            "now": now, "start": replay.start, "end": replay.end,
            "prog": state.get("prog", "--"), "verb": state.get("verb", "--"),
            "noun": state.get("noun", "--"), "alt": value("h"),
            "rate": "0" if landed else value("hdot"), "fwd": "0" if landed else value("fwd"),
            "say": say, "told": told, "alarm": state.get("alarm"),
            "lamps": [name for name, on in lamps.items() if on],
            "profile": replay.tracks["h"]}

# What was said at a moment, and the share of its time which has passed.
def speech(replay, elapsed):
    spoken = replay.spoken(replay.start + elapsed)
    if not spoken:
        return "", 0
    say, since, until = spoken
    return say, (replay.start + elapsed - since) / max(1, min(until - since, 15))

def ascent(replay, elapsed):
    now = min(replay.start + elapsed, replay.end)
    state, caution = replay.state, {}
    for event in replay.events[:replay.next]:
        caution.update(event.get("caution", {}))
    telemetry, sce = state.get("telemetry", True), state.get("sce", "NORMAL")
    status = state.get("status", "")
    # with the switch panel, the crew is you
    if replay.sceSwitch is not None:
        sce = replay.sceSwitch
        telemetry = not replay.struck or sce == "AUX"
        if not telemetry and state.get("sce") == "AUX":
            status = "TRY SCE TO AUX"
        caution["MASTER ALARM"] = replay.alarms > replay.acked
    # without the signal conditioning the ground only gets nonsense
    noise = random.Random(int(now * 3))
    def value(track, form):
        v = replay.value(track, now)
        if not telemetry:
            return "".join(noise.choice("0123456789?/-%=") for _ in range(5))
        return "-----" if v is None else form % v
    say, told = speech(replay, elapsed)
    return {"screen": "ascent", "title": "APOLLO 12  LAUNCH",
            "get": "T%s%02d:%02d" % (("-" if now < 0 else "+",) + divmod(int(abs(now)), 60)),
            "prog": state.get("prog", "--"), "verb": state.get("verb", "--"),
            "noun": state.get("noun", "--"), "alt": value("alt", "%.1f"),
            "vel": value("vi", "%d"), "rate": value("hdot", "%d"),
            "status": status, "sce": sce,
            "caution": [name for name, on in caution.items() if on],
            "say": say, "told": told}

def getText(seconds):
    s = int(seconds)
    return "%03d:%02d:%02d" % (s // 3600, s // 60 % 60, s % 60)

if __name__ == "__main__":
    import os
    import sys
    from replay import Replay

    here = os.path.dirname(os.path.abspath(__file__))
    nothing = lambda *a: None
    demo = Replay(os.path.join(here, "replay", "apollo11.json"), nothing, nothing, nothing, nothing, nothing)
    display = MissionControl()
    speed = float(sys.argv[1]) if len(sys.argv) > 1 else 10
    started = time.time()
    while True:
        elapsed = (time.time() - started) * speed
        running = demo.tick(elapsed)
        display.show(mission(demo, elapsed, getText))
        if not running:
            break
        time.sleep(0.2)
    time.sleep(3)
    display.show({"screen": "clock", "groups": [("AUSSEN", [("TEMPERATUR", "4.5", "°C")])]})
    time.sleep(8)
