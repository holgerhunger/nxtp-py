# nxtp-py

[![Test & Docker-Image](https://github.com/holgerhunger/nxtp-py/actions/workflows/docker.yml/badge.svg)](https://github.com/holgerhunger/nxtp-py/actions/workflows/docker.yml)

Python-Implementierung des **nxtp**-Zeitprotokolls (Network neXt Time Protocol) für den ZX Spectrum Next und andere Retro-Rechner.

Original-Projekt und Protokoll: [Threetwosevensixseven/nxtp](https://github.com/Threetwosevensixseven/nxtp) von Robin Verhagen-Guest ([Protokollbeschreibung](https://github.com/Threetwosevensixseven/nxtp/wiki/NXTP-Protocol)).

Enthalten:

- **Testclient**: Sendet nxtp-Anfragen und zeigt die gesendeten und empfangenen Daten übersichtlich an: farbiger Hex-Dump, Zerlegung in einzelne Felder mit Prüfung, Ergebnis, Antwortzeiten und eine Zusammenfassung bei mehreren Anfragen.
- **Server**: Ein nxtp-Zeitserver mit Python asyncio, als Docker-Container für den Betrieb auf einem eigenen V-Server. Er verhält sich wie der Original-Server und unterstützt alle Zeitzonencodes aus dem Wiki, inklusive Sommerzeit.

## Öffentlicher Server

Ein mit diesem Projekt betriebener Server ist frei nutzbar, über IPv4 und IPv6:

```
nxtp.softmill.de:12300
```

Auf dem ZX Spectrum Next: `.nxtp nxtp.softmill.de 12300 -z=W.EuropeStandardTime`

Getestet mit dem `.nxtp`-Client auf einem echten ZX Spectrum Next: Der Next fragt den Server beim Start über die `AUTOEXEC.BAS` ab und stellt damit seine Uhr ([Anleitung im nxtp-Wiki](https://github.com/Threetwosevensixseven/nxtp/wiki/Syncing-Date-and-Time-From-AUTOEXEC.BAS)).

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
python -m nxtp.client --host nxtp.softmill.de -4   # nur IPv4
python -m nxtp.client --host nxtp.softmill.de -6   # nur IPv6
python -m nxtp.client --help
```

Alternativ nach `pip install .` als Befehl `nxtp-client`.

### Konfiguration (`client.ini`)

Alle Parameter stehen in der INI-Datei. Die Kommandozeile überschreibt einzelne Werte. Gesucht wird `client.ini` im aktuellen Verzeichnis und danach im Projektverzeichnis. Mit `-c` lässt sich eine andere Datei angeben.

| Abschnitt   | Schlüssel         | Bedeutung                                                         |
|-------------|-------------------|-------------------------------------------------------------------|
| `server`    | `host`, `port`    | nxtp-Server (Standard `nxtp.softmill.de:12300`)                     |
|             | `connect_timeout`, `receive_timeout` | Timeouts in Sekunden                           |
|             | `ip_version`      | `auto`, `4` oder `6` (Kommandozeile: `-4` / `-6`)                 |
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
│ │    2–4 │ 63 65 74 │ Zeitzone      │ "cet" = CentralEu…   │ ✔ │ │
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

## Server

Der Server nimmt eine Anfrage an, antwortet mit der aktuellen Ortszeit der gewünschten Zeitzone und schließt die Verbindung. Ungültige Anfragen (falsche Prüfsumme, unbekannte Zeitzone, Datenmüll) werden wie beim Original-Server ohne Antwort getrennt.

Die Windows-Zeitzonencodes des Protokolls werden über die Zuordnungstabelle von [Unicode CLDR](https://github.com/unicode-org/cldr/blob/main/common/supplemental/windowsZones.xml) in IANA-Zonen umgesetzt (z.B. `W.EuropeStandardTime` → `Europe/Berlin`). Die Sommerzeit berechnet dann die IANA-Zeitzonendatenbank.

### Lokal starten (ohne Docker)

```bash
pip install -r requirements.txt
python -m nxtp.server                 # Werte aus server.ini
python -m nxtp.server -p 12301        # anderer Port
python -m nxtp.server --list-zones    # alle Codes mit IANA-Zone
python -m nxtp.client --host localhost
```

### Konfiguration

`server.ini` oder Umgebungsvariablen. Die Umgebungsvariablen haben Vorrang, damit sich der Container ohne eigene Datei konfigurieren lässt:

| `server.ini`             | Umgebungsvariable      | Standard  | Bedeutung                                            |
|--------------------------|------------------------|-----------|------------------------------------------------------|
| `[server] host`          | `NXTP_HOST`            | `0.0.0.0` | Bind-Adresse                                         |
| `[server] port`          | `NXTP_PORT`            | `12300`   | TCP-Port                                             |
| `[server] timeout`       | `NXTP_TIMEOUT`         | `5`       | max. Sekunden pro Verbindung                         |
| `[server] max_connections` | `NXTP_MAX_CONNECTIONS` | `100`   | gleichzeitige Verbindungen, weitere werden getrennt  |
| `[log] level`            | `NXTP_LOG_LEVEL`       | `INFO`    | `DEBUG`, `INFO`, `WARNING`, `ERROR`                  |
| `[log] hex`              | `NXTP_LOG_HEX`         | `true`    | empfangene und gesendete Bytes als Hex loggen        |
| –                        | `NXTP_CONFIG`          | –         | Pfad zu einer anderen INI-Datei                      |

Log-Beispiel:

```
2026-11-29 12:21:17 INFO    172.20.0.1:60828       CentralEuropeStandardTime → Europe/Budapest  29/11/2026 13:21:17 CET  (0.3 ms)
2026-11-29 12:21:17 INFO    172.20.0.1:60828         ◀ empfangen 01 03 63 65 74 0B
2026-11-29 12:21:17 INFO    172.20.0.1:60828         ▶ gesendet  01 0A 08 32 39 2F 31 31 2F 32 30 32 36 31 33 3A 32 31 3A 31 37 72
2026-11-29 12:20:43 INFO    172.20.0.1:41860       ABGELEHNT unbekannte Zeitzone "Nowhere"
```

Die TEST-Anfragen des Docker-Healthchecks (von 127.0.0.1) erscheinen nur auf Log-Level `DEBUG`.

### Docker

Ein fertiges Image für `linux/amd64` und `linux/arm64` liegt in der GitHub Container Registry:

```bash
docker pull ghcr.io/holgerhunger/nxtp-py:latest
docker run -d --name nxtp --restart unless-stopped -p 12300:12300 ghcr.io/holgerhunger/nxtp-py:latest
```

| Tag            | Inhalt                                       |
|----------------|----------------------------------------------|
| `latest`       | aktueller Stand von `main`                   |
| `0.2.0`, `0.2` | Releases (Git-Tags `v0.2.0` …)               |
| `sha-abc1234`  | ein bestimmter Commit                        |

GitHub Actions ([`.github/workflows/docker.yml`](.github/workflows/docker.yml)) erzeugt das Image bei jedem Push auf `main` und bei jedem Versions-Tag. Vorher laufen die Tests mit Python 3.10, 3.12 und 3.13 und ein Smoke-Test des Containers. Bei Pull Requests wird nur gebaut und getestet.

Neue Version veröffentlichen: Version in `pyproject.toml` und `nxtp/__init__.py` erhöhen, dann `git tag v0.3.0 && git push origin v0.3.0`.

Mit Docker Compose:

```bash
docker compose pull && docker compose up -d   # fertiges Image von GHCR verwenden
docker compose up -d --build     # oder lokal selbst bauen
docker compose logs -f           # Log verfolgen
docker compose ps                # Status, inkl. Healthcheck
docker compose down              # stoppen und entfernen
```

Der Container läuft ohne Root-Rechte, mit schreibgeschütztem Dateisystem, ohne Linux-Capabilities und mit Speicherlimit. Ein Healthcheck stellt jede Minute eine TEST-Anfrage an den eigenen Server. Die Logs werden auf 3 × 10 MB begrenzt.

### Auf einem V-Server einrichten

Beispiel für Debian oder Ubuntu:

```bash
# 1. Docker installieren (offizielles Skript, alternativ: https://docs.docker.com/engine/install/)
curl -fsSL https://get.docker.com | sh

# 2. Uhrzeit synchron halten. WICHTIG: Der Container nutzt die Uhr des Hosts!
timedatectl status               # "System clock synchronized: yes" muss erscheinen
sudo timedatectl set-ntp true    # falls nicht

# 3. Compose-Datei holen und fertiges Image starten (kein Git, kein Bauen nötig)
mkdir -p ~/nxtp && cd ~/nxtp
curl -fsSLO https://raw.githubusercontent.com/holgerhunger/nxtp-py/main/docker-compose.yml
sudo docker compose pull
sudo docker compose up -d

# 4. Port in der Firewall freigeben (falls ufw aktiv ist)
sudo ufw allow 12300/tcp

# 5. Von deinem PC aus testen
python -m nxtp.client --host <IP-oder-Name-des-V-Servers>
```

Aktualisieren: `cd ~/nxtp && sudo docker compose pull && sudo docker compose up -d`

Auf eine Version festlegen: In `docker-compose.yml` `image: ghcr.io/holgerhunger/nxtp-py:0.2` eintragen statt `latest`.

> Hinweis: Docker legt eigene Firewall-Regeln an. Ein mit `ports:` veröffentlichter Port ist deshalb auch dann erreichbar, wenn `ufw` ihn nicht freigibt. Wenn der Server nicht öffentlich sein soll, trage in `docker-compose.yml` `"127.0.0.1:12300:12300/tcp"` ein.

## Projektstruktur

```
nxtp/
  protocol.py       Kodierung und Dekodierung des Protokolls (gemeinsam für Client und Server)
  timezones.py      Zeitzonencodes (nxtp-Wiki) und IANA-Zuordnung (CLDR)
  config.py         INI-Konfiguration des Clients
  display.py        Konsolenausgabe des Clients (rich)
  client.py         Testclient
  server_config.py  Konfiguration des Servers (INI und Umgebungsvariablen)
  server.py         Server (asyncio)
  healthcheck.py    Docker-Healthcheck
client.ini          Beispielkonfiguration Client
server.ini          Beispielkonfiguration Server
Dockerfile, docker-compose.yml
.github/workflows/docker.yml   Tests, Image bauen, auf GHCR veröffentlichen
tests/              Unit- und Integrationstests: python -m unittest -v
```

## Roadmap

- [x] Testclient mit Konsolenausgabe und INI-Konfiguration
- [x] nxtp-Server in Python (nutzt `nxtp/protocol.py`)
- [x] Dockerfile und `docker-compose.yml` für den Betrieb auf einem V-Server
- [x] fertiges Image über GitHub Actions in der GitHub Container Registry bereitstellen

## Lizenz

Apache License 2.0, siehe [LICENSE](LICENSE). Das nxtp-Protokoll stammt von Robin Verhagen-Guest (© 2019-2023, Apache 2.0).
