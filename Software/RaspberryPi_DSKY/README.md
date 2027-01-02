# DSKY running on the RaspberryPI virtualAGC

Python Program(s) to run the DSKY

## Python install and repositorys

Neopixel Library from Adafruit
https://learn.adafruit.com/neopixels-on-raspberry-pi/python-usage

```
sudo pip3 install rpi_ws281x adafruit-circuitpython-neopixel
sudo python3 -m pip install --force-reinstall adafruit-blinka
```
## Reset Raspberry Pico HID
the Raspberry pi pico attached via USB seems to need a reset after the raspbery has booted, otherwise the HID Keyboard function is not recognized. Send a CTRL-D via Serial

```
sudo echo -en '\x04' > /dev/ttyACM0
```

## Virtual AGC installation

```
sudo apt-get install 
libsdl-dev
libncurses5-dev
liballegro4-dev
wx3.0-headers
tcl
tk
git
sudo apt-get install *wx*dev*
sudo apt-get install *wx*header*

git clone --depth 1 https://github.com/virtualagc/virtualagc

cd virtualagc
make install

================================================================
Run Virtual AGC from its desktop icon.
Or else, run Virtual AGC from a command-line as follows:
  cd ~/VirtualAGC/Resources
  ../bin/VirtualAGC
================================================================
```

## start virtualAGC

start virtualAGC in Forground to see output
```
/home/pi/VirtualAGC/bin/yaAGC --core="/home/pi/VirtualAGC/Luminary099.bin" --port=19797 --cfg="/home/pi/VirtualAGC/LM.ini"
```

start virtualAGC as Service without output to shell
```
/home/pi/VirtualAGC/bin/yaAGC --core="/home/pi/VirtualAGC/Luminary099.bin" --port=19797 --cfg="/home/pi/VirtualAGC/LM.ini"  &>/dev/null &
```

start piDSKY-bs.py
```
sudo python DSKY_RaspberryPI_virtualAGC/Software/RaspberryPi_DSKY/piDSKY-bs.py
```

`python3 piDSKY-bs.py --help` lists all options.

## Clock, replay and optional extras

All keys and some AGC commands to try: [MANUAL.md](../../MANUAL.md),
in German [HANDBUCH.md](../../HANDBUCH.md).

While nobody uses the DSKY it shows a clock. A key brings back the AGC, after
10 minutes without a key press the clock returns (`--idle-minutes`), or at once
after pressing `RSET` five times. These keys
have another meaning while the clock is shown:

| Key | Function |
|---|---|
| `1` | replay the Apollo 11 landing |
| `2` | replay the Apollo 12 launch |
| `3` | DSKY of the game Reentry, see [../reentry_bridge](../reentry_bridge/README.md) |
| `PRO` | show the clock and the Home Assistant values on the second display |
| `KEY REL` | show the status lamps there again, as after the start |
| `CLR` five times | shut down the Raspberry Pi |

The replays need no yaAGC, any key stops them. The timelines are in
`replay/apollo11.json` and `replay/apollo12.json`, further ones are added to
`REPLAYS` in `piDSKY-bs.py`.

The Apollo 12 launch shows the lightning strikes, the loss of the platform and
SCE to AUX. Its recording is `replay/apollo12.mp3` (not part of this
repository, https://apollojournals.org/afj/ap12fj/audio/a12a_000_00_00.mp3).
The caution lamps are only drawn by `mcc_dsi.py`.

```
curl -o replay/apollo12.mp3 https://apollojournals.org/afj/ap12fj/audio/a12a_000_00_00.mp3
```

The second display shows the time since the start (`--mission-time` for the time of the
mission) and everything that was said, taken from the Apollo Lunar Surface
Journal (`replay/apollo11_voice.json`). Lines marked "(Bord)" were only spoken
inside the lunar module.

The replay has sound if the recording is there (NASA Public Affairs loop, about
16 MB, not part of this repository) and `ffmpeg` is installed:

```
curl -o replay/apollo11.mp3 https://apollojournals.org/alsj/a11/a11a1023114-4746.mp3
```

It plays on the USB speaker `plughw:CARD=UACDemoV10`. `aplay -L` lists other
devices for `--audio`, `--audio none` turns the sound off. The volume is set
with `amixer -c UACDemoV10 set PCM 50%`. If sound and display are apart, change
`starts` in the timeline: the mission time at which the recording begins.

The Home Assistant values and the second Nextion display below are both
optional, the program runs without them.

## Home Assistant values (optional)

In clock mode the DSKY can show values from your Home Assistant. The settings
and the access token are not part of this repository, you have to create them:

1. Copy the example settings:

```
mkdir -p /home/pi/.config/dsky
cp /home/pi/DSKY_RaspberryPI_virtualAGC/Software/RaspberryPi_DSKY/ha.example.json /home/pi/.config/dsky/ha.json
```

2. Edit `/home/pi/.config/dsky/ha.json`: enter the address of your Home Assistant
and your own entities. You find their names in Home Assistant under
Developer Tools > States. Only entities with a number as state work.

3. In Home Assistant open your profile > Security > Long-lived access tokens and
create a token. It is shown only once. Save it, and nothing else, in the file
`ha_token` next to `ha.json`:

```
touch /home/pi/.config/dsky/ha_token
chmod 600 /home/pi/.config/dsky/ha_token
nano /home/pi/.config/dsky/ha_token
```

4. Restart `piDSKY-bs.py`. If something is wrong, it prints a line starting with
`Home Assistant`.

**Never commit the token.** It has all the rights of the user who created it.

| Setting | Meaning |
|---|---|
| `url` | address of Home Assistant |
| `every`, `show` | the DSKY registers show the values every 60 seconds for 10 seconds |
| `titles` | one title for each page, on the second display |
| `pages` | groups of values. The registers R1 to R3 show the first three of a page, the second display shows all |
| `entity`, `label` | the entity and its name on the second display |
| `scale` | factor for the registers, which have no decimal point: with 10, 7.4 is shown as +00074 |
| `digits` | decimal places on the second display. Default 1, for %, ppm and hPa 0 |

The second display has room for 11 values in two groups or 9 in three.
Use `--ha` for another path of `ha.json`, `ha_token` has to be in the same directory.

## DSI display instead of the second Nextion (optional)

`mcc_dsi.py` draws the same three screens on an 800x480 DSI display, mounted
upright. It needs the desktop (X), Pillow and tkinter, and the Gorton OTF files
in `/home/pi/.fonts`. Start the DSKY with `--dsi`. If the picture is upside
down, set `ROTATE` in `mcc_dsi.py` to 270, `BRIGHTNESS` there sets the
backlight. To test without the DSKY:

```
python3 mcc_dsi.py
```

## Second Nextion display (optional)

`mcc.py` draws a screen in the style of the Mission Control consoles: clock and
Home Assistant values, the status lamps while the AGC is used, or the descent
during the replay.

- Display: Nextion NX4827T043, mounted upright (272x480)
- Connection: USB serial adapter with CH340. Display TX to adapter RX, display RX
  to adapter TX, 5V and GND

The lamps are lettered with a Gorton font, so the display needs a TFT file. In
the Nextion Editor, make an empty project for this display with vertical
orientation (272x480) and iso-8859-1 encoding, add `gorton24.zi`, `gorton24b.zi`
and `gorton64.zi` from `hardware/nextion/fonts` in this order (fonts 0, 1, 2),
compile and upload the TFT file. Everything else is drawn with commands.

For another adapter change `PORT` at the top of `mcc.py`, `ls /dev/serial/by-id/`
shows the name. `BRIGHTNESS` sets the brightness in percent
by using darker colors. Dimming the backlight with `dim` made the display miss
commands here. To test the display, stop `piDSKY-bs.py` and run the demo:

```
cd /home/pi/DSKY_RaspberryPI_virtualAGC/Software/RaspberryPi_DSKY
python3 mcc.py
```

## Schaltpanel

Optional, mit eigenem Pico am USB: siehe [../pico_panel](../pico_panel/README.md).
