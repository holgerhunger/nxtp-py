# nxtp-py

Python-Implementierung des **nxtp**-Zeitprotokolls (Network neXt Time Protocol) für den ZX Spectrum Next und andere Retro-Rechner.

Original-Projekt und Protokoll: [Threetwosevensixseven/nxtp](https://github.com/Threetwosevensixseven/nxtp) von Robin Verhagen-Guest ([Protokollbeschreibung](https://github.com/Threetwosevensixseven/nxtp/wiki/NXTP-Protocol)).

Enthalten:

- **Testclient**: Sendet nxtp-Anfragen und zeigt die gesendeten und empfangenen Daten übersichtlich an: farbiger Hex-Dump, Zerlegung in einzelne Felder mit Prüfung, Ergebnis, Antwortzeiten und eine Zusammenfassung bei mehreren Anfragen.
- *(geplant)* **Server** als Docker-Container zum Betrieb auf einem eigenen V-Server.

## Installation

Voraussetzung: Python 3.10 oder neuer.

```bash
git clone https://github.com/holgerhunger/nxtp-py.git
cd nxtp-py
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

## Testclient verwenden

```bash
python -m nxtp.client                      # Werte aus client.ini
python -m nxtp.client -z W.EuropeStandardTime
python -m nxtp.client --test -n 5 -i 2     # 5× TEST-Modus, 2 s Abstand
python -m nxtp.client --raw "01 03 63 65 74 00"   # absichtlich falsche Prüfsumme
python -m nxtp.client -c anderer_server.ini --host localhost
python -m nxtp.client --help
```

Alternativ nach `pip install .` als Befehl `nxtp-client`.

### Konfiguration (`client.ini`)

Alle Parameter stehen in der INI-Datei. Die Kommandozeile überschreibt einzelne Werte. Gesucht wird `client.ini` im aktuellen Verzeichnis und danach im Projektverzeichnis. Mit `-c` lässt sich eine andere Datei angeben.

| Abschnitt   | Schlüssel         | Bedeutung                                                         |
|-------------|-------------------|-------------------------------------------------------------------|
| `server`    | `host`, `port`    | nxtp-Server (Standard `time.nxtel.org:12300`)                     |
|             | `connect_timeout`, `receive_timeout` | Timeouts in Sekunden                           |
| `request`   | `timezone`        | Zeitzonencode, z.B. `W.EuropeStandardTime` (Berlin), `cet`, `gmt`, `est`, leer bedeutet GMT. Unbekannte Codes werden gelb markiert, mit Vorschlag ([Liste](https://github.com/Threetwosevensixseven/nxtp/wiki/Timezone-Codes)) |
|             | `test_mode`       | `true` sendet `tEsT` (Antwort immer GMT)                          |
|             | `raw_hex`         | beliebige Anfrage-Bytes als Hex für Fehlertests                   |
| `run`       | `count`, `interval` | Anzahl der Anfragen (0 = endlos) und Pause in Sekunden          |
| `display`   | `hexdump`, `fields`, `color` | Anzeigeoptionen                                        |

### Beispielausgabe

```
┌─ ▶ Gesendet — 6 Bytes ──────────────────────────────────────────┐
│ Offset  Hex                ASCII                                 │
│ 0000    01 03 63 65 74 0B  ..cet.                                │
│ │      0 │ 01       │ Version       │ 1                    │ ✔ │ │
│ │      1 │ 03       │ Payload-Länge │ 3 Bytes              │ ✔ │ │
│ │    2–4 │ 63 65 74 │ Zeitzone      │ "cet"                │   │ │
│ │      5 │ 0B       │ Prüfsumme     │ 0x0B (erwartet 0x0B) │ ✔ │ │
└──────────────────────────────────────────────────────────────────┘
┌─ ◀ Empfangen — 22 Bytes ────────────────────────────────────────┐
│ 0000    01 0A 08 32 39 2F 31 31 2F 32 30 32 36 31 32 3A  ...    │
│ 0010    32 35 3A 31 33 73                                25:13s │
│ ...  Datum "29/11/2026" ✔   Uhrzeit "12:25:13" ✔   Prüfsumme ✔  │
└──────────────────────────────────────────────────────────────────┘
┌─ Ergebnis ──────────────────────────────────────────────────────┐
│ Serverzeit         2026-11-29 12:25:13                          │
│ Antwortzeit (RTT)  22.5 ms                                      │
│ Status             OK — Antwort gültig                          │
└──────────────────────────────────────────────────────────────────┘
```

### Exit-Codes

| Code | Bedeutung                                   |
|------|---------------------------------------------|
| 0    | alle Anfragen erfolgreich                   |
| 1    | Konfigurations- oder Aufruffehler           |
| 2    | Netzwerkfehler, Timeout oder keine Antwort  |
| 3    | Antwort empfangen, aber ungültig            |

## Projektstruktur

```
nxtp/
  protocol.py   Kodierung und Dekodierung des Protokolls (gemeinsam für Client und Server)
  config.py     Laden der INI-Konfiguration
  display.py    Konsolenausgabe (rich)
  client.py     Testclient
client.ini      Beispielkonfiguration
tests/          Unit-Tests: python -m unittest -v
```

## Roadmap

- [x] Testclient mit Konsolenausgabe und INI-Konfiguration
- [ ] nxtp-Server in Python (nutzt `nxtp/protocol.py`)
- [ ] Dockerfile und `docker-compose.yml` für den Betrieb auf einem V-Server

## Lizenz

Apache License 2.0, siehe [LICENSE](LICENSE). Das nxtp-Protokoll stammt von Robin Verhagen-Guest (© 2019-2023, Apache 2.0).
