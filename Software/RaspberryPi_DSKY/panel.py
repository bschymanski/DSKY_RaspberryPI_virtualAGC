# The switch panel: a Raspberry Pi Pico on USB, see Software/pico_panel.
# Without a panel everything works as before.
#
# Panel       talks to the Pico over its serial port
# Controller  decides what the switches do; it only calls the functions of the
#             "dsky" object it is given, so it can be tested without hardware
import glob
import time

import serial

# the second serial port of the Pico which boot.py has named DSKY_Panel
PORT = "/dev/serial/by-id/*DSKY_Panel*-if02"
NAMES = ("apollo11", "apollo12", "sce", "display", "sound", "button")

class Panel:
    def __init__(self, pattern=PORT, log=print):
        self.pattern, self.log = pattern, log
        self.port = None
        self.buffer = b""
        self.retry = self.heard = self.sent = 0
        self.lampMode = None

    def close(self):
        if self.port is not None:
            try:
                self.port.close()
            except OSError:
                pass
            self.log("Switch panel is gone")
        self.port, self.buffer, self.lampMode = None, b"", None

    def open(self, now):
        if now < self.retry:
            return
        self.retry = now + 2
        found = glob.glob(self.pattern)
        if not found:
            return
        try:
            self.port = serial.Serial(found[0], 115200, timeout=0, write_timeout=0.2)
        except (OSError, serial.SerialException) as msg:
            self.log("Switch panel: " + str(msg))
            return
        self.heard = now
        self.log("Switch panel found")

    # The positions which have arrived since the last call, oldest first
    def read(self):
        now = time.time()
        if self.port is None:
            self.open(now)
        if self.port is None:
            return []
        try:
            self.buffer += self.port.read(256)
        except (OSError, serial.SerialException):
            self.close()
            return []
        states = []
        *lines, self.buffer = self.buffer.split(b"\n")
        for line in lines:
            words = line.split()
            if len(words) == len(NAMES) + 1 and words[0] == b"P":
                states.append({n: w == b"1" for n, w in zip(NAMES, words[1:])})
                self.heard = now
        # the Pico reports every second
        if now - self.heard > 5:
            self.close()
        return states

    # 0 off, 1 on, 2 blinking
    def lamp(self, mode):
        now = time.time()
        if self.port is None or (mode == self.lampMode and now - self.sent < 1):
            return
        try:
            self.port.write(b"L %d\n" % mode)
        except (OSError, serial.SerialException):
            self.close()
            return
        self.lampMode, self.sent = mode, now

# dsky must offer: start(key), stop(), running() -> key of the running
# simulation or None, replay() -> the Replay or None, display(house),
# sound(on)
class Controller:
    REPLAYS = (("apollo11", "1"), ("apollo12", "2"))

    def __init__(self, panel, dsky):
        self.panel, self.dsky = panel, dsky
        self.state = None

    def poll(self):
        for state in self.panel.read():
            self.apply(state)
        if self.panel.port is None:
            self.state = None
        self.update()

    def apply(self, new):
        old, self.state = self.state, new
        changed = lambda name: old is None or old[name] != new[name]
        if changed("sound"):
            self.dsky.sound(new["sound"])
        if changed("display"):
            self.dsky.display(not new["display"])
        # the first report only tells where the switches are, it starts nothing
        if old is None:
            return
        for name, key in self.REPLAYS:
            if not changed(name):
                continue
            if new[name]:
                self.dsky.start(key)
            elif self.dsky.running() == key:
                self.dsky.stop()
        if changed("button") and new["button"]:
            replay = self.dsky.replay()
            if replay is not None:
                replay.acked = replay.alarms

    # hands the SCE switch to the simulation and lights the lamp
    def update(self):
        replay = self.dsky.replay()
        if replay is not None:
            replay.sceSwitch = None if self.state is None else "AUX" if self.state["sce"] else "NORMAL"
        if self.state is None:
            return
        # pressing the button also tests its lamp
        if self.state["button"]:
            self.panel.lamp(1)
        elif replay is not None and replay.alarms > replay.acked:
            self.panel.lamp(2)
        else:
            self.panel.lamp(0)
