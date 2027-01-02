# DSKY manual

[Deutsche Fassung](HANDBUCH.md)

What the keys do depends on what the DSKY is showing. After power-on it shows
the clock.

## Overview

| Mode | Start | End |
|---|---|---|
| Clock | after power-on, by itself after 10 min without a key press in AGC mode | – |
| AGC | while the clock is shown, any key except `1` `2` `3` `PRO` `KEY REL` `CLR` | `RSET` 5 times in a row, or no key press for 10 min |
| Apollo 11 landing | while the clock is shown, `1` | any key |
| Apollo 12 launch | while the clock is shown, `2` | any key |
| The game Reentry | while the clock is shown, `3` | `RSET` 5 times in a row |

## Clock

| Display | Meaning |
|---|---|
| PROG | week of the year |
| VERB NOUN | year |
| R1 | day and month |
| R2 | hour and minute |
| R3 | second and hundredths |

If Home Assistant is set up, values from the house appear there regularly for a
few seconds: VERB 16, NOUN is the number of the page, UPLINK ACTY is lit.

| Key | Effect |
|---|---|
| `1` | replay the Apollo 11 landing |
| `2` | replay the Apollo 12 launch |
| `3` | DSKY of the game Reentry |
| `PRO` | second display: clock and values from the house |
| `KEY REL` | second display: back to the lamps |
| `CLR` 5 times | shut down the Raspberry Pi, see below |
| any other | AGC mode. This first key only wakes the DSKY, the AGC does not receive it |

Two lamps tell something about the Raspberry Pi: TEMP means that the fan is
running, TRACKER that the time is not synchronized with the internet.

### Switching off

While the clock is shown, press `CLR` 5 times in a row, with at most 3 seconds
between the keys. The displays go dark and the Raspberry Pi shuts down. After
about 30 seconds the power supply can be unplugged. To switch on, plug it in
again.

## Replays (`1` and `2`)

They run by themselves, with sound if the recording is there. At the end the
last picture stays for a minute, then the clock returns.

## The game Reentry (`3`)

The bridge must be running on the PC, see
[Software/reentry_bridge](Software/reentry_bridge/README.md). All keys go to the
game. The clock returns after pressing `RSET` 5 times, or when the bridge has
been silent for 15 seconds.

## AGC mode

This runs the original software of the lunar module (tested with Luminary 210).
A command usually consists of a VERB (what to do), a NOUN (with what) and `ENTR`.

Pressing `RSET` 5 times in a row brings back the clock. The AGC keeps running.

### The keys

| Key | Effect |
|---|---|
| `VERB`, `NOUN` | followed by two digits |
| `+`, `-` | sign, makes the entry a decimal number |
| `ENTR` | execute, or accept the entry |
| `CLR` | clear the number being entered |
| `PRO` | proceed, accept what is proposed |
| `KEY REL` | give the display back to the AGC when the KEY REL lamp is lit |
| `RSET` | turn off the error lamps |

### To try out

Best in this order:

| Entry | What happens |
|---|---|
| `VERB 36 ENTR` | restarts the AGC software ("fresh start"), the display goes blank |
| `VERB 37 ENTR 00 ENTR` | program 00, idling |
| `VERB 35 ENTR` | lamp test: 8 everywhere, all lamps lit. The eights stay afterwards |
| `VERB 16 NOUN 36 ENTR` | clock of the AGC, running: R1 hours, R2 minutes, R3 seconds in hundredths |
| `VERB 25 NOUN 36 ENTR` | set the AGC clock, see below |
| `VERB 16 NOUN 65 ENTR` | the AGC clock as well, as sampled time |
| `VERB 05 NOUN 09 ENTR` | the latest alarm codes, 00000 means none |
| `VERB 91 ENTR` | checksums of the memory. `VERB 33 ENTR` shows the next bank, `VERB 34 ENTR` ends it |

Set the AGC clock to 12:34:00, always with a sign and five digits:

```
VERB 25 NOUN 36 ENTR
+00012 ENTR
+00034 ENTR
+00000 ENTR
```

The AGC remembers the running display: `KEY REL` cancels an entry you have
begun, such as `VERB 05`, and the running display comes back.

### When a lamp is lit

| Lamp | What to do |
|---|---|
| OPR ERR | the entry was wrong: `RSET`, then enter it again |
| KEY REL | the AGC wants to show something: `KEY REL` |
| PROG | program alarm: look at the code with `VERB 05 NOUN 09 ENTR`, then `RSET` |

## Switch panel

The switches are described in [Software/pico_panel](Software/pico_panel/README.md)
(in German). The panel is still being built.
