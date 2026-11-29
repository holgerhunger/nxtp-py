"""Rich console rendering of nxtp packets and exchanges."""

from __future__ import annotations

from datetime import datetime, timezone

from rich.console import Console, Group
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from .protocol import Field, Packet

# One colour per field, cycled; used both in the hex dump and the field table
FIELD_STYLES = ["bold cyan", "bold magenta", "bold yellow", "bold green", "bold blue", "bold red", "bright_white"]


def _style_map(pkt: Packet) -> dict[int, str]:
    styles: dict[int, str] = {}
    for i, f in enumerate(pkt.fields):
        style = FIELD_STYLES[i % len(FIELD_STYLES)]
        for off in range(f.offset, f.offset + len(f.raw)):
            styles[off] = style
    return styles


def hexdump(pkt: Packet, width: int = 16) -> Table:
    styles = _style_map(pkt)
    table = Table(show_header=True, header_style="dim", box=None, pad_edge=False)
    table.add_column("Offset", style="dim", no_wrap=True)
    table.add_column("Hex", no_wrap=True)
    table.add_column("ASCII", no_wrap=True)
    data = pkt.raw
    for start in range(0, len(data), width):
        chunk = data[start:start + width]
        hx, asc = Text(), Text()
        for i, b in enumerate(chunk):
            st = styles.get(start + i, "red")
            hx.append(f"{b:02X}", style=st)
            if i != len(chunk) - 1:
                hx.append(" ")
            asc.append(chr(b) if 32 <= b < 127 else ".", style=st)
        table.add_row(f"{start:04X}", hx, asc)
    return table


def _status(ok: bool | None) -> Text:
    if ok is None:
        return Text("")
    return Text("✔", style="green") if ok else Text("✘", style="bold red")


def field_table(pkt: Packet) -> Table:
    table = Table(show_header=True, header_style="bold", expand=False)
    table.add_column("Offset", justify="right", style="dim")
    table.add_column("Bytes", no_wrap=True)
    table.add_column("Feld")
    table.add_column("Wert")
    table.add_column("", justify="center")
    for i, f in enumerate(pkt.fields):
        style = FIELD_STYLES[i % len(FIELD_STYLES)]
        table.add_row(_offset(f), Text(_hex(f.raw, 12), style=style), Text(f.name, style=style),
                      f.value, _status(f.ok))
    return table


def _offset(f: Field) -> str:
    if len(f.raw) <= 1:
        return str(f.offset)
    return f"{f.offset}–{f.offset + len(f.raw) - 1}"


def _hex(data: bytes, limit: int) -> str:
    s = " ".join(f"{b:02X}" for b in data[:limit])
    return s + (" …" if len(data) > limit else "")


def packet_panel(title: str, pkt: Packet, show_hex: bool, show_fields: bool, border: str) -> Panel:
    parts = []
    if show_hex:
        parts.append(hexdump(pkt) if pkt.raw else Text("(keine Daten)", style="dim"))
    if show_fields and pkt.fields:
        parts.append(Text(""))
        parts.append(field_table(pkt))
    for warn in pkt.warnings:
        parts.append(Text(f"⚠ {warn}", style="bold yellow"))
    for err in pkt.errors:
        parts.append(Text(f"⚠ {err}", style="bold red"))
    if not parts:
        parts.append(Text(pkt.raw.hex(" ").upper()))
    return Panel(Group(*parts), title=f"{title} — {len(pkt.raw)} Bytes", title_align="left",
                 border_style=border)


def fmt_ms(seconds: float | None) -> str:
    return "–" if seconds is None else f"{seconds * 1000:.1f} ms"


def result_panel(exchange) -> Panel:
    t = Table.grid(padding=(0, 2))
    t.add_column(style="bold")
    t.add_column()
    resp = exchange.response
    if resp is not None and resp.result is not None:
        t.add_row("Serverzeit", Text(resp.result.strftime("%Y-%m-%d %H:%M:%S"), style="bold green"))
    now_local = datetime.now().astimezone()
    t.add_row("Lokale Systemzeit", now_local.strftime("%Y-%m-%d %H:%M:%S %Z"))
    t.add_row("UTC", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"))
    t.add_row("Verbindungsaufbau", fmt_ms(exchange.connect_time))
    t.add_row("Antwortzeit (RTT)", fmt_ms(exchange.rtt))
    if exchange.remote:
        t.add_row("Gegenstelle", exchange.remote)

    if exchange.error:
        status, border = Text(f"FEHLER: {exchange.error}", style="bold red"), "red"
    elif resp is not None and resp.valid:
        status, border = Text("OK — Antwort gültig", style="bold green"), "green"
    else:
        status, border = Text("Antwort ungültig", style="bold red"), "red"
    t.add_row("Status", status)
    return Panel(t, title="Ergebnis", title_align="left", border_style=border)


def summary_table(exchanges: list) -> Table:
    table = Table(title="Zusammenfassung", header_style="bold")
    table.add_column("#", justify="right")
    table.add_column("Zeitpunkt")
    table.add_column("Serverzeit")
    table.add_column("RTT", justify="right")
    table.add_column("Status")
    for ex in exchanges:
        server = ex.response.result.strftime("%Y-%m-%d %H:%M:%S") if ex.response and ex.response.result else "–"
        if ex.ok:
            status = Text("OK", style="green")
        else:
            status = Text(ex.error or "; ".join(ex.response.errors if ex.response else []), style="red")
        table.add_row(str(ex.number), ex.started.strftime("%H:%M:%S"), server, fmt_ms(ex.rtt), status)
    ok = [e.rtt for e in exchanges if e.ok and e.rtt is not None]
    if ok:
        table.caption = (f"{len(ok)}/{len(exchanges)} erfolgreich · RTT min {min(ok)*1000:.1f} / "
                         f"Ø {sum(ok)/len(ok)*1000:.1f} / max {max(ok)*1000:.1f} ms")
    else:
        table.caption = f"0/{len(exchanges)} erfolgreich"
    return table


def make_console(color: bool) -> Console:
    return Console(highlight=False, no_color=not color)
