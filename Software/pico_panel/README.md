# Schaltpanel

Ein eigener Raspberry Pi Pico (oder Pico W) im Panel, per USB am Pi. Er meldet
nur die Stellungen und schaltet die Lampe; was passiert, entscheidet
`../RaspberryPi_DSKY/panel.py`. Ohne Panel läuft alles wie bisher.

## Pico vorbereiten

1. BOOTSEL gedrückt halten, Pico einstecken, das CircuitPython-UF2 (Version 8
   oder neuer, passend für Pico bzw. Pico W, von circuitpython.org) auf das
   Laufwerk RPI-RP2 kopieren.
2. `boot.py` und `code.py` auf das Laufwerk CIRCUITPY kopieren.
3. Einmal ab- und wieder anstecken. Danach gibt es unter `/dev/serial/by-id/`
   einen Eintrag mit `DSKY_Panel`.
4. Das DSKY-Programm neu starten (oder den Pi).

## Verdrahtung

| Teil                | Pico-Signal | Pico-Pin | zweiter Anschluss |
|---------------------|-------------|----------|-------------------|
| Schalter Apollo 11  | GP2         | 4        | GND               |
| Schalter Apollo 12  | GP3         | 5        | GND               |
| Schalter SCE        | GP4         | 6        | GND               |
| Schalter Display    | GP5         | 7        | GND               |
| Schalter Sound      | GP6         | 9        | GND               |
| Taster MASTER ALARM | GP7         | 10       | GND               |
| Lampe im Taster     | GP8         | 11       | über Transistor   |

GND liegt z. B. auf Pin 3, 8, 13 und 38. Widerstände an den Eingängen braucht
es nicht.

Lampe (NPN-Transistor, z. B. BC337 oder 2N2222):

    GP8 --[1 kOhm]-- Basis
    Emitter -- GND
    Kollektor -- Lampe (-)
    Lampe (+) -- VBUS (Pin 40, 5 V)

**Vorher prüfen:** die Spannung der Lampe im KD2-22. So wie oben geht eine
5-V-Lampe mit eingebautem Widerstand. Eine nackte LED braucht zusätzlich einen
Vorwiderstand, eine 12-V- oder 24-V-Lampe leuchtet an 5 V nicht richtig.
Welche Lötfahnen Kontakt und Lampe sind, mit dem Multimeter prüfen; beim
Taster das Paar nehmen, das nur gedrückt Durchgang hat.

Wirkt ein Schalter verkehrt herum: in `code.py` den passenden Eintrag in
`INVERT` auf `True` setzen.

## Funktion

| Bedienung            | oben / gedrückt            | unten                 |
|----------------------|----------------------------|-----------------------|
| Apollo 11, Apollo 12 | startet die Simulation     | beendet sie           |
| SCE                  | AUX                        | NORM                  |
| Display              | Lampen                     | Werte aus dem Haus    |
| Sound                | Ton an                     | Ton aus               |
| MASTER ALARM         | quittiert, testet die Lampe |                      |

Gestartet wird nur beim Umlegen: Steht ein Schalter beim Einschalten schon
oben, erst nach unten und wieder nach oben. Mit Panel ist SCE bei Apollo 12
Handarbeit: Nach dem Blitz bleiben die Daten gestört, bis der Schalter auf AUX
steht. Die Lampe blinkt bei Alarmen (Apollo 12 Blitz, Apollo 11
Programmalarme), bis du sie quittierst. Die Tasten am DSKY gehen weiterhin.
