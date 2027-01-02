# Connects the game Reentry with the DSKY on the Raspberry Pi.
# Runs on the PC with the game and needs nothing but Python 3:
#
#   python reentry_bridge.py <address of the Raspberry Pi>
#
# Reentry writes what its DSKYs show to two files. This program sends the one
# of the spacecraft you are in to the Pi, and hands the keys which are pressed
# on the Pi to the game. One socket does both, so the answers of the Pi
# normally pass the Windows firewall without a rule.
import argparse
import json
import os
import socket
import time

FOLDER = os.path.join(os.path.expanduser("~"), "AppData", "LocalLow",
                      "Wilhelmsen Studios", "ReEntry", "Export", "Apollo")
# file, the value which tells whether you are in this craft, its number in the
# game and the number of its first DSKY key
CRAFTS = {"CM": ("outputAGC.json", "IsInCM", 2, 1),
          "LM": ("outputLGC.json", "IsInLM", 3, 7)}
# the keys in the order in which the game numbers them
KEYS = "VN+-0123456789CPKER"
PUSH_BUTTON = 1

def command(craft, key):
    _, _, number, first = CRAFTS[craft]
    return {"TargetCraft": number, "MessageType": PUSH_BUTTON,
            "ID": first + KEYS.index(key), "ToPos": 0}

class Files:
    def __init__(self, folder):
        self.folder = folder
        self.seen = {}
        self.states = {}

    # Reads what has changed. Returns (craft, state), or (None, {}) when you
    # are in neither of them.
    def read(self):
        for craft, (name, _, _, _) in CRAFTS.items():
            path = os.path.join(self.folder, name)
            try:
                info = os.stat(path)
                stamp = (info.st_mtime_ns, info.st_size)
                if self.seen.get(craft) == stamp:
                    continue
                with open(path, encoding="utf-8-sig") as f:
                    state = json.load(f)
            except (OSError, ValueError):
                # missing, or the game is just writing it: try again
                continue
            if isinstance(state, dict):
                self.seen[craft], self.states[craft] = stamp, state
        here = [c for c, state in self.states.items() if state.get(CRAFTS[c][1])]
        if not here:
            return None, {}
        craft = max(here, key=lambda c: self.seen[c])
        return craft, self.states[craft]

class Bridge:
    def __init__(self, pi, game, folder, log=print):
        self.pi, self.game, self.log = pi, game, log
        self.files = Files(folder)
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.socket.bind(("", 0))
        self.socket.setblocking(False)
        self.last, self.sent, self.craft = None, 0, None

    def step(self):
        craft, state = self.files.read()
        if craft != self.craft:
            self.log("You are in the %s" % craft if craft else "You are in no Apollo craft")
            self.craft = craft
        packet = json.dumps({"craft": craft, "state": state}).encode()
        # once a second in any case, so that the Pi knows we are here
        if packet != self.last or time.time() - self.sent >= 1:
            self.last, self.sent = packet, time.time()
            self.send(packet, self.pi)
        while True:
            try:
                data, sender = self.socket.recvfrom(2048)
            except BlockingIOError:
                return
            except OSError:
                # Windows reports here that nobody listens on the other side
                return
            # only the Pi may press keys
            if sender[0] == self.pi[0]:
                self.key(data)

    def key(self, data):
        try:
            key = json.loads(data)["key"]
        except (ValueError, KeyError, TypeError):
            return
        if not isinstance(key, str) or len(key) != 1 or key not in KEYS or self.craft is None:
            return
        self.log("Key " + key)
        self.send(json.dumps(command(self.craft, key)).encode(), self.game)

    def send(self, packet, where):
        try:
            self.socket.sendto(packet, where)
        except OSError as msg:
            self.log("Cannot send to %s: %s" % (where[0], msg))

def main():
    cli = argparse.ArgumentParser(description="Connects Reentry with the DSKY on the Raspberry Pi.")
    cli.add_argument("pi", help="Address of the Raspberry Pi.")
    cli.add_argument("--port", help="Port of the DSKY program, default 8052.", type=int, default=8052)
    cli.add_argument("--game-port", help="Port of Reentry, default 8051.", type=int, default=8051)
    cli.add_argument("--folder", help="Folder with outputAGC.json and outputLGC.json.", default=FOLDER)
    args = cli.parse_args()
    if not os.path.isdir(args.folder):
        print("Folder not found: " + args.folder)
        print("Is the export switched on in the settings of Reentry?")
        return
    pi = (socket.gethostbyname(args.pi), args.port)
    bridge = Bridge(pi, ("127.0.0.1", args.game_port), args.folder)
    print("Sending to %s:%d, stop with Ctrl+C" % pi)
    try:
        while True:
            bridge.step()
            time.sleep(0.03)
    except KeyboardInterrupt:
        pass

if __name__ == "__main__":
    main()
