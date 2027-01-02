# DSKY-Handbuch

[English version](MANUAL.md)

Was die Tasten tun, hängt davon ab, was das DSKY gerade zeigt. Nach dem
Einschalten läuft die Uhr.

## Kurzübersicht

| Betriebsart | Starten | Beenden |
|---|---|---|
| Uhr | nach dem Einschalten, von selbst nach 10 min ohne Taste im AGC-Betrieb | – |
| AGC | bei der Uhr eine Taste außer `1` `2` `3` `PRO` `KEY REL` `CLR` | 5× `RSET` hintereinander, oder 10 min keine Taste drücken |
| Apollo-11-Landung | bei der Uhr `1` | beliebige Taste |
| Apollo-12-Start | bei der Uhr `2` | beliebige Taste |
| Spiel Reentry | bei der Uhr `3` | 5× `RSET` hintereinander |

## Uhr

| Anzeige | Bedeutung |
|---|---|
| PROG | Kalenderwoche |
| VERB NOUN | Jahr |
| R1 | Tag und Monat |
| R2 | Stunde und Minute |
| R3 | Sekunde und Hundertstel |

Ist Home Assistant eingerichtet, erscheinen dort regelmäßig für einige Sekunden
Werte aus dem Haus: VERB 16, NOUN ist die Nummer der Seite, UPLINK ACTY leuchtet.

| Taste | Wirkung |
|---|---|
| `1` | Apollo-11-Landung abspielen |
| `2` | Apollo-12-Start abspielen |
| `3` | DSKY des Spiels Reentry |
| `PRO` | zweites Display: Uhr und Werte aus dem Haus |
| `KEY REL` | zweites Display: wieder die Lampen |
| 5× `CLR` | Raspberry Pi herunterfahren, siehe unten |
| jede andere | AGC-Betrieb. Diese erste Taste weckt nur, der AGC bekommt sie nicht |

Zwei Lampen melden etwas über den Raspberry Pi: TEMP heißt, der Lüfter läuft,
TRACKER, die Uhrzeit ist nicht mit dem Internet abgeglichen.

### Ausschalten

Bei laufender Uhr 5× `CLR` hintereinander drücken, mit höchstens 3 Sekunden
Pause dazwischen. Die Anzeigen werden dunkel und der Raspberry Pi fährt
herunter. Nach etwa 30 Sekunden kann das Netzteil gezogen werden. Zum
Einschalten das Netzteil wieder einstecken.

## Wiedergaben (`1` und `2`)

Sie laufen von selbst, mit Ton, wenn die Aufnahme vorhanden ist. Am Ende bleibt
das letzte Bild noch eine Minute stehen, dann kommt die Uhr.

## Spiel Reentry (`3`)

Auf dem PC muss die Brücke laufen, siehe
[Software/reentry_bridge](Software/reentry_bridge/README.md). Alle Tasten gehen
ins Spiel. Die Uhr kommt zurück nach 5× `RSET` oder wenn die Brücke
15 Sekunden schweigt.

## AGC-Betrieb

Hier läuft die echte Software der Mondlandefähre (getestet mit Luminary 210).
Ein Befehl besteht meist aus VERB (was tun), NOUN (womit) und `ENTR`.

5× `RSET` hintereinander bringt die Uhr zurück. Der AGC läuft dabei weiter.

### Die Tasten

| Taste | Wirkung |
|---|---|
| `VERB`, `NOUN` | danach zwei Ziffern eingeben |
| `+`, `-` | Vorzeichen, macht die Eingabe zur Dezimalzahl |
| `ENTR` | ausführen oder Eingabe übernehmen |
| `CLR` | angefangene Zahl löschen |
| `PRO` | weiter, Vorschlag annehmen |
| `KEY REL` | Anzeige wieder dem AGC überlassen, wenn die Lampe KEY REL leuchtet |
| `RSET` | Fehlerlampen löschen |

### Zum Ausprobieren

Am besten in dieser Reihenfolge:

| Eingabe | Was passiert |
|---|---|
| `VERB 36 ENTR` | Neustart der AGC-Software („fresh start“), Anzeige wird leer |
| `VERB 37 ENTR 00 ENTR` | Programm 00, Leerlauf |
| `VERB 35 ENTR` | Lampentest: überall 8, alle Lampen an. Die Achten bleiben danach stehen |
| `VERB 16 NOUN 36 ENTR` | Uhr des AGC, läuft mit: R1 Stunden, R2 Minuten, R3 Sekunden in Hundertsteln |
| `VERB 25 NOUN 36 ENTR` | AGC-Uhr stellen, siehe unten |
| `VERB 16 NOUN 65 ENTR` | ebenfalls die AGC-Uhr, als abgetastete Zeit |
| `VERB 05 NOUN 09 ENTR` | die letzten Alarmcodes, 00000 heißt keiner |
| `VERB 91 ENTR` | Prüfsummen des Speichers. `VERB 33 ENTR` zeigt die nächste Bank, `VERB 34 ENTR` beendet |

AGC-Uhr auf 12:34:00 stellen, immer mit Vorzeichen und fünf Ziffern:

```
VERB 25 NOUN 36 ENTR
+00012 ENTR
+00034 ENTR
+00000 ENTR
```

Der AGC merkt sich die laufende Anzeige: Eine angefangene Eingabe wie
`VERB 05` bricht `KEY REL` ab, und die laufende Anzeige kommt zurück.

### Wenn etwas leuchtet

| Lampe | Was tun |
|---|---|
| OPR ERR | Eingabe war falsch: `RSET`, dann neu eingeben |
| KEY REL | der AGC möchte etwas anzeigen: `KEY REL` |
| PROG | Programmalarm: Code mit `VERB 05 NOUN 09 ENTR` ansehen, dann `RSET` |

## Schaltpanel

Die Schalter sind in [Software/pico_panel](Software/pico_panel/README.md)
beschrieben. Es ist noch im Bau.
