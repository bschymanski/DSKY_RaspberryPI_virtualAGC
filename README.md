# DSKY_RaspberryPI_virtualAGC

A replica of the Apollo DSKY, the display and keyboard of the Apollo Guidance
Computer (AGC), running on a Raspberry Pi with the
[Virtual AGC](https://www.ibiblio.org/apollo/index.html).

<p align="center">
  <img src="images/clock-lamps.jpg" width="560" alt="DSKY with the status lamps on the left and the clock on the right"><br>
  <em>As in the original, with the status lamps on the left. While nobody uses it, the right display is a clock: week 53, the year 2027, 2 January, 12:52 and the seconds.</em>
</p>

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

## Pictures

<table>
  <tr>
    <td width="50%" valign="top"><img src="images/apollo12-liftoff.jpg" alt="DSKY at the liftoff of Apollo 12"><br><b>Apollo 12 launch:</b> liftoff. Program 11 shows velocity, altitude rate and altitude, the left display the data of the mission and what is being said.</td>
    <td width="50%" valign="top"><img src="images/apollo12-lightning.jpg" alt="DSKY replaying the Apollo 12 launch, with caution lamps lit"><br><b>Apollo 12, 40 seconds after liftoff:</b> lightning has struck, the caution lamps are lit and the telemetry on the left is garbled.</td>
  </tr>
  <tr>
    <td width="50%" valign="top"><img src="images/apollo11-descent.jpg" alt="DSKY during the Apollo 11 landing"><br><b>Apollo 11 landing:</b> ignition for the descent in program 63, with the altitude profile on the left. COMP ACTY is lit.</td>
    <td width="50%" valign="top"><img src="images/clock-house-values.jpg" alt="DSKY showing the clock and values of the house"><br><b>Clock with house values:</b> after pressing PRO, the left display shows the time and values from Home Assistant, such as temperature and rain.</td>
  </tr>
  <tr>
    <td width="50%" valign="top"><img src="images/house-values-registers.jpg" alt="DSKY showing values of the house in the registers"><br><b>House values in the registers:</b> VERB 16 NOUN 01 shows the first page for a few seconds: 3.2 °C, 99 % humidity and the day's high of 5.4 °C, temperatures in tenths. UPLINK ACTY is lit.</td>
  </tr>
</table>

## Keys

While the clock is shown:

| Key | Function |
|---|---|
| `1` | replay the Apollo 11 landing, any key stops it |
| `2` | replay the Apollo 12 launch, any key stops it |
| `3` | DSKY of the game Reentry, `RSET` five times ends it |
| `PRO` / `KEY REL` | second display: house values / status lamps |
| `CLR` five times | shut down the Raspberry Pi |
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
