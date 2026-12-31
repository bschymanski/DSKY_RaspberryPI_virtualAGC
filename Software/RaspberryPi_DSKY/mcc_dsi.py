# The Mission Control screen on a DSI display, instead of the second Nextion.
# It takes the same data as mcc.MissionControl. The pictures are drawn with PIL
# in a process of its own, so the DSKY never waits for them. Its window is one
# the window manager does not handle: it never takes the keyboard away from the
# terminal of the DSKY.
# "python3 mcc_dsi.py" shows a demo, "python3 mcc_dsi.py --preview DIR" saves
# pictures of the three screens.
import glob
import io
import json
import os
import subprocess
import sys
import threading
import time

from PIL import Image, ImageDraw, ImageFont

import mcc

# The picture stands upright, like the Nextion did.
WIDTH, HEIGHT = 480, 800
# Degrees the picture is turned counterclockwise for the display, which is
# 800x480. 270 if it is mounted the other way round. A desktop which already
# stands upright is taken into account.
ROTATE = 90
# Backlight from 0 to 255, darker saves power. Only root can set it, as the
# DSKY runs.
BRIGHTNESS = 128
FONTS = "/home/pi/.fonts"

BLACK = (0, 0, 0)
TEXT = (215, 235, 255)
DIM = (105, 130, 160)
GRID = (45, 65, 90)
AMBER = (255, 176, 0)
LAMP_COLORS = {None: (36, 38, 40), "white": (255, 245, 225), "yellow": (255, 190, 40)}
LAMP_LETTERS = (130, 135, 135)

fonts = {}

def font(size, narrow=False):
    if (size, narrow) not in fonts:
        name = "Gorton-Condensed.otf" if narrow else "Gorton-Normal-120.otf"
        try:
            fonts[size, narrow] = ImageFont.truetype(os.path.join(FONTS, name), size)
        except OSError:
            fonts[size, narrow] = ImageFont.truetype("DejaVuSansMono.ttf", size)
    return fonts[size, narrow]

# The Gorton files have no punctuation, the glyphs are empty or missing. Those
# characters are drawn with the strokes of mcc.py.
def stroked(char):
    return char == "°" or (char in mcc.GLYPHS and not ("A" <= char <= "Z" or
                           "0" <= char <= "9" or char in "+- "))

def capitals(f):
    top, bottom = f.getbbox("H")[1], f.getbbox("H")[3]
    return top, bottom - top

def advance(f, char):
    if stroked(char):
        return capitals(f)[1] / 6 * (2.4 if char in ".,:!'" else 5)
    return f.getlength(char)

def length(f, text):
    return sum(advance(f, char) for char in text)

class Canvas:
    def __init__(self):
        self.image = Image.new("RGB", (WIDTH, HEIGHT), BLACK)
        self.draw = ImageDraw.Draw(self.image)

    # y is the middle of the capitals, x the left, middle or right end. A text
    # wider than "most" is set narrower, then smaller.
    def text(self, x, y, text, size=22, color=TEXT, align="l", narrow=False, most=None):
        text = mcc.plain(str(text))     # no umlauts in the font
        f = font(size, narrow)
        if most and length(f, text) > most:
            narrow, f = True, font(size, True)
            while size > 10 and length(f, text) > most:
                size -= 1
                f = font(size, True)
        x -= {"l": 0, "m": 0.5, "r": 1}[align] * length(f, text)
        top, cap = capitals(f)
        for char in text:
            if stroked(char):
                self.strokes(x + advance(f, char) / 2, y - cap / 2, char, cap / 6, color)
            else:
                self.draw.text((x, y - top - cap / 2), char, font=f, fill=color)
            x += advance(f, char)

    def strokes(self, middle, top, char, unit, color):
        width = max(2, round(unit * 0.65))
        for points in mcc.strokes(char):
            p = [(middle + (px - 2) * unit, top + py * unit) for px, py in points]
            self.draw.line(p, fill=color, width=width, joint="curve")

    # digits in cells of one width, so that a running clock stands still
    def digits(self, x, y, text, size, color=TEXT):
        f = font(size)
        widths = [f.getlength("0") if c.isdigit() else advance(f, c) for c in text]
        x -= sum(widths) / 2
        for char, w in zip(text, widths):
            self.text(x + w / 2, y, char, size, color, "m")
            x += w

    def line(self, y, color=GRID, x0=0, x1=WIDTH):
        self.draw.line((x0, y, x1, y), fill=color, width=2)

    def header(self, title, station):
        self.text(12, 24, title, 28, most=456)
        self.text(12, 56, station, 22, DIM)
        self.line(78, DIM)

# ---- idle: clock and the values of the house ----
def clock(c, data):
    now = time.localtime(data.get("time", time.time()))
    c.header("MANNED SPACECRAFT CENTER", "HOUSTON")
    c.text(WIDTH / 2, 102, "LOCAL TIME", 20, DIM, "m")
    c.digits(WIDTH / 2, 156, time.strftime("%H:%M:%S", now), 76)
    c.digits(WIDTH / 2, 222, time.strftime("%d.%m.%Y", now), 36)
    c.line(256, DIM)
    c.text(12, 278, "HOUSE SYSTEMS TELEMETRY", 22, DIM, most=456)
    c.line(300)
    groups = data["groups"]
    if not groups:
        c.text(12, 330, "NO DATA", 24, AMBER)
        return
    count = sum(len(rows) for _, rows in groups)
    height = min(58, (HEIGHT - 304 - 44 * len(groups)) // max(1, count))
    size = min(36, height - 6)
    y = 304
    for title, rows in groups:
        c.text(12, y + 25, title, 24, AMBER)
        c.line(y + 25, GRID, 24 + length(font(24), mcc.plain(title)))
        y += 44
        for label, value, unit in rows:
            middle = y + height / 2
            c.text(12, middle, label, 22, DIM, most=200)
            c.text(400, middle, value, size, align="r", most=180)
            c.text(412, middle, unit, 22, DIM, most=64)
            y += height

# ---- the status lamps of the DSKY ----
def lamps(c, data):
    for i, name in enumerate(mcc.LAMPS):
        color = data["lamps"][i]
        x, y = 8 + 236 * (i // 7), 8 + 113 * (i % 7)
        c.draw.rectangle((x, y, x + 227, y + 105), fill=LAMP_COLORS[color])
        lines = name.split()
        for k, line in enumerate(lines):
            c.text(x + 114, y + 53 + 40 * (k - (len(lines) - 1) / 2), line, 32,
                   BLACK if color else LAMP_LETTERS, "m", most=210)

# ---- mission replay ----
PX, PY, PW, PH = 70, 432, 390, 160

def point(data, t, feet):
    span = data["end"] - data["start"]
    return (PX + (t - data["start"]) / span * PW, PY + PH - feet / 50000 * PH)

def mission(c, data):
    c.header(data["title"], "GUIDO / FIDO")
    c.text(12, 98, data["label"], 20, DIM)
    c.digits(WIDTH / 2, 138, data["get"], 56)
    c.line(174, DIM)
    for x, key in ((80, "prog"), (240, "verb"), (400, "noun")):
        c.text(x, 195, key, 22, DIM, "m")
        c.text(x, 232, data[key], 42, align="m")
    c.line(262, DIM)
    for i, (name, key) in enumerate((("ALTITUDE FT", "alt"), ("ALT RATE FPS", "rate"),
                                     ("FWD VEL FPS", "fwd"))):
        c.text(12, 292 + 46 * i, name, 22, DIM, most=230)
        c.text(466, 292 + 46 * i, data[key], 36, align="r")
    c.line(414, DIM)
    # profile: scales, grid and the planned path, dim
    for feet in (0, 10000, 20000, 30000, 40000, 50000):
        y = PY + PH - feet / 50000 * PH
        c.line(y, GRID, PX, PX + PW)
        if feet % 20000 == 10000:
            c.text(PX - 10, y, "%dK" % (feet // 1000), 18, DIM, "r")
    for i in range(5):
        x = PX + PW * i // 4
        c.draw.line((x, PY, x, PY + PH), fill=GRID, width=2)
    profile = data["profile"]
    c.draw.line([point(data, t, feet) for t, feet in profile], fill=DIM, width=2)
    # the path flown so far, bright
    now = data["now"]
    if now > data["start"]:
        times = [data["start"]] + [t for t, _ in profile if data["start"] < t < now] + [now]
        flown = [point(data, t, mcc.altitude(profile, t)) for t in times]
        c.draw.line(flown, fill=TEXT, width=4)
    c.line(604, DIM)
    lines = mcc.wrap(data["say"].upper(), 30, 100)
    while lines and not lines[-1]:
        lines.pop()
    pages = max(1, (len(lines) + 3) // 4)
    first = 4 * min(pages - 1, int(data["told"] * pages))
    for i, line in enumerate(lines[first:first + 4]):
        c.text(12, 628 + 30 * i, line, 24, most=456)
    c.line(742)
    if data["alarm"]:
        c.text(12, 763, "--- PROGRAM ALARM " + data["alarm"] + " ---", 26, AMBER, most=456)
    else:
        c.text(12, 763, mcc.PHASES.get(data["prog"], ""), 24, DIM)
    c.text(12, 788, " ".join(name + " LT" for name in data["lamps"]), 20, AMBER, most=456)

# ---- launch replay ----
# The caution lamps of the command module which Conrad named.
CAUTION = ("MASTER ALARM", "ISS", "FC 1", "FC 2", "FC 3", "FC DISC", "AC BUS 1",
           "AC OVLD 1", "AC OVLD 2", "BUS A", "BUS B")

def ascent(c, data):
    c.header(data["title"], "BOOSTER / EECOM")
    c.digits(WIDTH / 2, 124, data["get"], 56)
    c.line(164, DIM)
    for x, key in ((80, "prog"), (240, "verb"), (400, "noun")):
        c.text(x, 184, key, 22, DIM, "m")
        c.text(x, 220, data[key], 42, align="m")
    c.line(250, DIM)
    for i, (name, key) in enumerate((("ALTITUDE NM", "alt"), ("VELOCITY FPS", "vel"),
                                     ("ALT RATE FPS", "rate"))):
        c.text(12, 280 + 46 * i, name, 22, DIM, most=230)
        c.text(466, 280 + 46 * i, data[key], 36, align="r")
    c.line(402, DIM)
    for i, name in enumerate(CAUTION + ("SCE " + data["sce"],)):
        x, y = 8 + 156 * (i % 3), 412 + 46 * (i // 3)
        lit = name in data["caution"]
        color = (255, 70, 50) if name == "MASTER ALARM" else AMBER
        if name == "SCE AUX":
            lit, color = True, TEXT
        c.draw.rectangle((x, y, x + 151, y + 40), fill=color if lit else LAMP_COLORS[None])
        c.text(x + 76, y + 21, name, 20, BLACK if lit else LAMP_LETTERS, "m", most=142)
    c.line(604, DIM)
    lines = mcc.wrap(data["say"].upper(), 30, 100)
    while lines and not lines[-1]:
        lines.pop()
    pages = max(1, (len(lines) + 3) // 4)
    first = 4 * min(pages - 1, int(data["told"] * pages))
    for i, line in enumerate(lines[first:first + 4]):
        c.text(12, 628 + 30 * i, line, 24, most=456)
    c.line(742)
    c.text(12, 772, data["status"], 26, AMBER, most=456)

def render(data):
    c = Canvas()
    {"clock": clock, "lamps": lamps, "mission": mission, "ascent": ascent}[data["screen"]](c, data)
    return c.image

# shown until the DSKY sends something: all lamps off
DARK = {"screen": "lamps", "lamps": [None] * len(mcc.LAMPS)}

# Used by the DSKY like mcc.MissionControl: show() only remembers the data, a
# thread passes it on to the process which draws.
class MissionControl:
    def __init__(self, log=print):
        self.log = log
        self.data = dict(DARK)
        threading.Thread(target=self.run, daemon=True).start()

    def show(self, data):
        self.data = data

    def run(self):
        env = dict(os.environ)
        env.setdefault("DISPLAY", ":0")
        env.setdefault("XAUTHORITY", "/home/pi/.Xauthority")
        while True:
            try:
                child = subprocess.Popen([sys.executable, os.path.abspath(__file__), "--window"],
                                         stdin=subprocess.PIPE, env=env)
                sent = None
                while child.poll() is None:
                    line = json.dumps(self.data)
                    if line != sent:
                        child.stdin.write((line + "\n").encode())
                        child.stdin.flush()
                        sent = line
                    time.sleep(0.1)
                self.log("Mission Control display: window closed")
            except OSError as msg:
                self.log("Mission Control display: " + str(msg))
            time.sleep(5)

# The drawing process: one line of JSON on stdin for each change.
def window():
    import tkinter

    latest = {"data": DARK}

    def read():
        for line in sys.stdin:
            latest["data"] = json.loads(line)
        os._exit(0)     # the DSKY has ended

    # keep the screen from switching off
    for option in (("s", "off"), ("s", "noblank"), ("-dpms",)):
        subprocess.call(("xset",) + option)
    for path in glob.glob("/sys/class/backlight/*/brightness"):
        try:
            with open(path, "w") as f:
                f.write(str(BRIGHTNESS))
        except OSError:
            pass
    root = tkinter.Tk()
    root.overrideredirect(True)
    # the desktop may turn the screen upright itself (/usr/share/dispsetup.sh)
    upright = root.winfo_screenheight() > root.winfo_screenwidth()
    angle = (ROTATE - 90) % 360 if upright else ROTATE
    turned = angle in (90, 270)
    root.geometry("%dx%d+0+0" % ((HEIGHT, WIDTH) if turned else (WIDTH, HEIGHT)))
    label = tkinter.Label(root, bd=0, bg="black", cursor="none")
    label.pack()
    threading.Thread(target=read, daemon=True).start()
    drawn = [None, None]

    def update():
        data = latest["data"]
        # the clock runs by itself
        key = (data, int(time.time()) if data["screen"] == "clock" else None)
        if key != drawn[0]:
            drawn[0] = key
            ppm = io.BytesIO()
            render(data).rotate(angle, expand=True).save(ppm, "PPM")
            drawn[1] = tkinter.PhotoImage(data=ppm.getvalue(), format="PPM")
            label.configure(image=drawn[1])
        root.lift()     # stay above the panel of the desktop
        root.after(100, update)

    update()
    root.mainloop()

def demo_replay():
    from replay import Replay

    here = os.path.dirname(os.path.abspath(__file__))
    nothing = lambda *a: None
    return Replay(os.path.join(here, "replay", "apollo11.json"), nothing, nothing, nothing, nothing, nothing)

HOUSE = [("AUSSEN", [("TEMPERATUR", "-3.5", "°C"), ("FEUCHTE", "87", "%"), ("TAGESMAX", "-0.8", "°C")]),
         ("REGEN", [("HEUTE", "0.0", "mm"), ("GESTERN", "2.4", "mm"), ("WOCHE", "11.8", "mm"),
                    ("MONAT", "64.2", "mm")]),
         ("ARBEITSZIMMER", [("TEMPERATUR", "21.4", "°C"), ("LUFTDRUCK", "1018", "hPa")])]

# pictures with made up values
def preview(folder):
    render({"screen": "clock", "groups": HOUSE}).save(os.path.join(folder, "clock.png"))
    on = [None] * len(mcc.LAMPS)
    on[0], on[4], on[9] = "white", "white", "yellow"
    render({"screen": "lamps", "lamps": on}).save(os.path.join(folder, "lamps.png"))
    replay = demo_replay()
    elapsed = 0
    while elapsed < (replay.end - replay.start) * 0.6:
        elapsed += 1
        replay.tick(elapsed)
    render(mcc.mission(replay, elapsed, mcc.getText)).save(os.path.join(folder, "mission.png"))

def demo(speed):
    replay = demo_replay()
    display = MissionControl()
    started = time.time()
    while True:
        elapsed = (time.time() - started) * speed
        running = replay.tick(elapsed)
        display.show(mcc.mission(replay, elapsed, mcc.getText))
        if not running:
            break
        time.sleep(0.2)
    time.sleep(3)
    display.show({"screen": "clock", "groups": HOUSE})
    time.sleep(8)

if __name__ == "__main__":
    if sys.argv[1:] == ["--window"]:
        window()
    elif sys.argv[1:2] == ["--preview"]:
        preview(sys.argv[2])
    else:
        demo(float(sys.argv[1]) if len(sys.argv) > 1 else 10)
