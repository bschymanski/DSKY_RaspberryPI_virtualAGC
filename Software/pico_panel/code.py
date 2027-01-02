# Switch panel of the DSKY, for CircuitPython on a Raspberry Pi Pico (W).
# It only reports the positions and drives the lamp; what a switch does is
# decided on the Pi (panel.py).
#
# To the Pi:    "P 0 0 0 1 1 0"  Apollo 11, Apollo 12, SCE, display, sound, button
#               1 = switch up, or button pressed
# From the Pi:  "L 0" lamp off, "L 1" on, "L 2" blinking
import time

import board
import digitalio
import usb_cdc

# each switch closes its pin to GND
INPUTS = (board.GP2,   # Apollo 11
          board.GP3,   # Apollo 12
          board.GP4,   # SCE, up = AUX
          board.GP5,   # display, up = lamps
          board.GP6,   # sound, up = on
          board.GP7)   # MASTER ALARM button
# set to True for a switch or button which is closed in the other position
INVERT = (False, False, False, False, False, False)
LAMP = board.GP8       # to the base of the transistor, through 1 kOhm

SETTLE = 0.03          # the contacts bounce shorter than this
REPEAT = 1.0           # the positions are sent again after this time
LOST = 5.0             # without word from the Pi the lamp goes out

pins = []
for pin in INPUTS:
    p = digitalio.DigitalInOut(pin)
    p.switch_to_input(pull=digitalio.Pull.UP)
    pins.append(p)
lamp = digitalio.DigitalInOut(LAMP)
lamp.switch_to_output(value=False)

port = usb_cdc.data
port.timeout = 0
port.write_timeout = 0

def read():
    return [int((not p.value) != invert) for p, invert in zip(pins, INVERT)]

state = seen = read()
changed = sent = heard = 0.0
mode = "0"
received = b""

while True:
    now = time.monotonic()
    raw = read()
    if raw != seen:
        seen, changed = raw, now
    send = now - sent >= REPEAT
    if seen != state and now - changed >= SETTLE:
        state, send = seen, True
    if send:
        sent = now
        if port.connected:
            port.write(("P " + " ".join(str(v) for v in state) + "\n").encode())

    if port.in_waiting:
        received = (received + port.read(port.in_waiting))[-64:]
        while b"\n" in received:
            line, received = received.split(b"\n", 1)
            if line[:2] == b"L ":
                mode, heard = line[2:3].decode(), now
    if now - heard > LOST:
        mode = "0"
    lamp.value = mode == "1" or (mode == "2" and now % 0.5 < 0.25)
    time.sleep(0.005)
