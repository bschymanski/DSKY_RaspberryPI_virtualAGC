# DSKY_RaspberryPI_virtualAGC

A replica of the Apollo DSKY, the display and keyboard of the Apollo Guidance
Computer (AGC), running on a Raspberry Pi with the
[Virtual AGC](https://www.ibiblio.org/apollo/index.html).

![IMG20220515180143](https://user-images.githubusercontent.com/34037236/168482523-51550361-b104-4aed-b4e6-c1eda090f97c.jpg)

![IMG20220515180613](https://user-images.githubusercontent.com/34037236/168482532-626c5fa9-ba0b-4ddf-bf31-4df63c0a53ae.jpg)

## What it can do

- **Run the original software:** the lunar module software Luminary runs in the
  Virtual AGC, this DSKY is its display and keyboard.
- **Replay missions:** the Apollo 11 landing and the Apollo 12 launch with the
  lightning strikes, with the original sound.
- **Play Reentry:** the DSKY shows the displays of the game
  [Reentry](https://reentrygame.com) and its keys work in the spacecraft.
- **Be a clock:** while nobody uses it, it shows date and time, and on request
  values from Home Assistant.
- **Show more on a second display:** the status lamps, the clock or the
  course of the mission, on a DSI or a Nextion display.

A panel with switches for the simulations is in the making.

## Keys

While the clock is shown:

| Key | Function |
|---|---|
| `1` | replay the Apollo 11 landing, any key stops it |
| `2` | replay the Apollo 12 launch, any key stops it |
| `3` | DSKY of the game Reentry, `RSET` five times ends it |
| `PRO` / `KEY REL` | second display: house values / status lamps |
| any other | use the AGC, `RSET` five times ends it |

Everything else, with AGC commands to try, is in the manual:
**[English](MANUAL.md)** | **[Deutsch](HANDBUCH.md)**

## Where to find what

| Folder | Content |
|---|---|
| [Software/RaspberryPi_DSKY](Software/RaspberryPi_DSKY/README.md) | the DSKY program: installation, start, options, second display, Home Assistant |
| [Software/RaspberryPI_PICO_HID](Software/RaspberryPI_PICO_HID/README.md) | the keyboard, a Raspberry Pi Pico |
| [Software/reentry_bridge](Software/reentry_bridge/README.md) | connection to Reentry, runs on the PC with the game |
| [Software/pico_panel](Software/pico_panel/README.md) | the switch panel (in German, not tested with the hardware yet) |
| [hardware](hardware/README.md) | parts used |
| [hardware/nextion](hardware/nextion/README.md) | files for the EL display |

## Sources

- Nearly everything about the AGC and the DSKY is on the
  [Virtual AGC site](https://www.ibiblio.org/apollo/index.html). Its GitHub
  repository has the Python scripts this project started from.
- CAD drawings: [rrainey/agc-mechanical-cad](https://github.com/rrainey/agc-mechanical-cad)
