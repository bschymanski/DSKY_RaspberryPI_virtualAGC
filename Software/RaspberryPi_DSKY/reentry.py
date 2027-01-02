# Shows the DSKY of the game Reentry and sends it the keys. On the PC with the
# game, Software/reentry_bridge must run. Like the replay, this only calls the
# functions it is given, so it can be tested without the hardware.
import json
import socket
import time

PORT = 8052
LOST = 5        # seconds without a packet until the connection counts as lost
KEYS = "VN+-0123456789CPKER"

FIELDS = {"PROG1": "ProgramD1", "PROG2": "ProgramD2", "VERB1": "VerbD1",
          "VERB2": "VerbD2", "NOUN1": "NounD1", "NOUN2": "NounD2"}
for r in (1, 2, 3):
    FIELDS["R%d_1" % r] = "Register%dSign" % r
    for d in range(1, 6):
        FIELDS["R%d_%d" % (r, d + 1)] = "Register%dD%d" % (r, d)

LAMPS = {"UPLINK ACTY": "IlluminateUplinkActy", "NO ATT": "IlluminateNoAtt",
         "STBY": "IlluminateStby", "KEY REL": "IlluminateKeyRel",
         "OPR ERR": "IlluminateOprErr", "TEMP": "IlluminateTemp",
         "GIMBAL LOCK": "IlluminateGimbalLock", "PROG": "IlluminateProg",
         "RESTART": "IlluminateRestart", "TRACKER": "IlluminateTracker",
         "ALT": "IlluminateAlt", "VEL": "IlluminateVel"}

# What a state of the game looks like on the DSKY: texts, lamps, comp acty, blinking
def picture(state):
    texts = {}
    flashing = bool(state.get("IsFlashing"))
    for field, name in FIELDS.items():
        value = state.get(name)
        # only signs the display knows, anything else could be a command to it
        char = " " if value is None else str(value)[:1]
        texts[field] = char if char and char in "0123456789+-" else " "
    # the display blinks by itself, so the game must not do it as well
    if not flashing:
        for hide, name in (("HideVerb", "VERB"), ("HideNoun", "NOUN")):
            if state.get(hide):
                texts[name + "1"] = texts[name + "2"] = " "
    lamps = {lamp: bool(state.get(name)) for lamp, name in LAMPS.items()}
    return texts, lamps, "1" if state.get("IlluminateCompLight") else "0", 1 if flashing else 0

class Reentry:
    def __init__(self, text, lamp, compacty, vnblink, port=PORT, log=print):
        self.text, self.lamp, self.compacty, self.vnblink = text, lamp, compacty, vnblink
        self.log = log
        self.state, self.craft = {}, None
        self.sender, self.heard = None, 0
        self.forget()
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.socket.bind(("", port))
            self.socket.setblocking(False)
        except OSError as msg:
            self.log("No connection to Reentry possible: " + str(msg))
            self.socket = None

    # call this after the display has been cleared
    def forget(self):
        self.shown = {}

    def connected(self):
        return time.time() - self.heard < LOST

    # Takes what has arrived, only the newest counts. Call it in every mode,
    # otherwise old packets pile up.
    def poll(self):
        if self.socket is None:
            return
        for _ in range(200):
            try:
                data, sender = self.socket.recvfrom(8192)
            except OSError:
                return
            try:
                packet = json.loads(data)
                craft, state = packet["craft"], packet["state"]
            except (ValueError, KeyError, TypeError):
                continue
            if not isinstance(state, dict):
                continue
            if not self.connected():
                self.log("Reentry is connected from " + sender[0])
            self.craft, self.state = craft, state
            self.sender, self.heard = sender, time.time()

    def change(self, name, value, draw):
        if self.shown.get(name) != value:
            self.shown[name] = value
            draw(value)

    def draw(self):
        texts, lamps, acty, blink = picture(self.state)
        for lamp, on in lamps.items():
            self.change("lamp " + lamp, on, lambda v: self.lamp(lamp, v))
        self.change("acty", acty, self.compacty)
        self.change("blink", blink, self.vnblink)
        for field, char in texts.items():
            self.change(field, char, lambda v: self.text(field, v))

    def key(self, key):
        key = {"_": "-", "=": "+"}.get(key, key)
        if len(key) != 1 or key not in KEYS or not self.connected():
            return
        try:
            self.socket.sendto(json.dumps({"key": key}).encode(), self.sender)
        except OSError as msg:
            self.log("Key not sent: " + str(msg))
