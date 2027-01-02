# Reentry

Shows the DSKY of the game [Reentry](https://reentrygame.com) on the Raspberry Pi
DSKY, for the command module and the lunar module. The keys go to the game.

1. Switch on the export of the computer displays in the settings of Reentry.
2. Install Python 3 on the PC with the game and copy `reentry_bridge.py` there.
3. Start it with the address of the Raspberry Pi and leave it running:

```
python reentry_bridge.py 192.168.178.20
```

4. On the DSKY, press `3` while the clock is shown.

Pressing `RSET` five times in a row brings back the clock. It also returns by
itself if the bridge has been silent for 15 seconds.

The bridge reads `outputAGC.json` and `outputLGC.json` in
`AppData\LocalLow\Wilhelmsen Studios\ReEntry\Export\Apollo` (`--folder` for
another place), sends them to UDP port 8052 of the Pi and the keys to UDP port
8051 of the game.
