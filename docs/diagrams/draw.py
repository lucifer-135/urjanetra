"""Writes architecture.svg and loop.svg, the two diagrams uploaded with the submission.

Run from the repository root after `npm ci` in frontend/ (the fonts come from there):
    python docs/diagrams/draw.py
    node docs/diagrams/export.mjs
"""

import base64
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
FONTS = HERE.parent.parent / "frontend" / "node_modules" / "@fontsource-variable"

# The dashboard's own colours (frontend/src/styles/tokens.css).
FOREST, FIELD, MOLTEN, BRICK = "#0f3b2c", "#156038", "#f0a830", "#a8321e"
MIST, PAPER, RULE, LICHEN, TINT = "#f6f8f4", "#ffffff", "#d9e0db", "#5c6f66", "#e3efe6"


def font_face(family: str, folder: str, file: str) -> str:
    data = base64.b64encode((FONTS / folder / "files" / file).read_bytes()).decode()
    return (
        f"@font-face{{font-family:'{family}';font-weight:100 900;"
        f"src:url(data:font/woff2;base64,{data}) format('woff2')}}"
    )


def text(x, y, content, size=17, colour=FOREST, weight=400, anchor="start", head=False) -> str:
    family = "SoraEmbed,DMEmbed" if head else "DMEmbed"
    return (
        f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" font-weight="{weight}" '
        f'fill="{colour}" text-anchor="{anchor}">{escape(content)}</text>'
    )


def rect(x, y, w, h, fill=PAPER, stroke=RULE, radius=14, extra="") -> str:
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{fill}" '
        f'stroke="{stroke}" stroke-width="1.5" {extra}/>'
    )


def arrow(path, colour=FIELD, dashed=False, width=2.5, both=False) -> str:
    dash = ' stroke-dasharray="7 6"' if dashed else ""
    head = {FIELD: "field", MOLTEN: "molten", BRICK: "brick", LICHEN: "lichen"}[colour]
    return (
        f'<path d="{path}" fill="none" stroke="{colour}" stroke-width="{width}"{dash} '
        f'marker-end="url(#{head})"' + (f' marker-start="url(#{head})"' if both else "") + "/>"
    )


def badge(x, y, label, fill=FOREST) -> str:
    return f'<circle cx="{x}" cy="{y}" r="15" fill="{fill}"/>' + text(
        x, y + 5.5, str(label), 15, PAPER, 700, "middle", head=True
    )


def card(x, y, w, h, title, lines, number=None) -> str:
    left = x + 56 if number else x + 20
    parts = [rect(x, y, w, h)]
    if number:
        parts.append(badge(x + 29, y + 29, number))
    parts.append(text(left, y + 35, title, 18, weight=600, head=True))
    parts += [text(left, y + 60 + 22 * i, line, 16, LICHEN) for i, line in enumerate(lines)]
    return "".join(parts)


def document(width, height, title, subtitle, body) -> str:
    markers = "".join(
        f'<marker id="{name}" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="5" '
        f'markerHeight="5" orient="auto-start-reverse"><path d="M0 0 10 5 0 10z" fill="{colour}"/></marker>'
        for name, colour in (("field", FIELD), ("molten", MOLTEN), ("brick", BRICK), ("lichen", LICHEN))
    )
    fonts = font_face("SoraEmbed", "sora", "sora-latin-wght-normal.woff2")
    # The latin-ext file holds the rupee sign.
    fonts += font_face("DMEmbed", "dm-sans", "dm-sans-latin-wght-normal.woff2")
    fonts += font_face("DMExt", "dm-sans", "dm-sans-latin-ext-wght-normal.woff2")
    body = body.replace('font-family="DMEmbed"', 'font-family="DMEmbed,DMExt"')
    body = body.replace('font-family="SoraEmbed,DMEmbed"', 'font-family="SoraEmbed,DMEmbed,DMExt"')
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}"><style>{fonts}</style><defs>{markers}</defs>'
        f'<rect width="{width}" height="{height}" fill="{MIST}"/>'
        + text(48, 66, title, 34, weight=700, head=True).replace("DMEmbed", "DMEmbed,DMExt")
        + text(48, 98, subtitle, 18, LICHEN).replace('"DMEmbed"', '"DMEmbed,DMExt"')
        + body
        + "</svg>"
    )


def architecture() -> str:
    b = []
    # Columns: factory, backend, people.
    b.append(rect(48, 128, 340, 812, TINT, "none", 20))
    b.append(rect(444, 128, 692, 812, TINT, "none", 20))
    b.append(rect(1192, 128, 360, 812, TINT, "none", 20))
    b.append(text(72, 166, "FACTORY (SIMULATED)", 14, FIELD, 700, head=True))
    b.append(text(468, 166, "BACKEND: ONE FASTAPI PROCESS", 14, FIELD, 700, head=True))
    b.append(text(1216, 166, "PEOPLE", 14, FIELD, 700, head=True))

    b.append(card(72, 190, 292, 172, "Plant simulator", [
        "Demo Foundry A, 112 days", "Two 650 kW induction furnaces",
        "Auxiliary loads and motors", "Heats, shifts, weather, faults",
        "Stages 1–2: machines, sensors"]))
    b.append(rect(62, 500, 312, 420, "none", LICHEN, 16, 'stroke-dasharray="7 6"'))
    b.append(text(82, 530, "Edge path (runs locally)", 15, LICHEN, 600))
    b.append(card(82, 548, 272, 92, "Modbus TCP meters", ["Emulated energy meters"]))
    b.append(card(82, 678, 272, 92, "Edge gateway", ["Outbox and local alarms"]))
    b.append(card(82, 808, 272, 92, "MQTT broker", ["Eclipse Mosquitto"]))
    b.append(arrow("M310 362 V544", LICHEN, True))
    b.append(arrow("M310 640 V674", LICHEN, True))
    b.append(arrow("M310 770 V804", LICHEN, True))

    stages = [
        ("Ingestion and rollups", "1-minute readings into 15-minute and daily values"),
        ("Energy KPIs", "Energy per tonne, tariff cost, CO2, power factor, kVA"),
        ("Models", "Baseline regression, waste rules, anomaly, motor health"),
        ("Advice", "Recommendations, melting plans (PuLP, CBC), upgrades"),
        ("Workflow", "Hard limits, approval, alerts, hash-chained event log"),
        ("Verification", "Savings against adjusted baseline, output and rejects"),
    ]
    for i, (title, line) in enumerate(stages):
        y = 190 + i * 118
        b.append(card(480, y, 492, 88, title, [line], number=i + 3))
        if i:
            b.append(arrow(f"M726 {y - 30} V{y - 4}"))
    # Re-measure loop from verification back to KPIs.
    b.append(arrow("M480 824 H462 V352 H476", MOLTEN))
    b.append(text(456, 590, "re-measure", 15, FOREST, 600, "middle").replace(
        "<text ", '<text transform="rotate(-90 456 590)" '))

    b.append(rect(1004, 190, 108, 678, FOREST, FOREST))
    for i, word in enumerate(["SQLite", "store"]):
        b.append(text(1058, 523 + 26 * i, word, 18, PAPER, 600, "middle", head=True))
    for i in range(6):
        y = 234 + i * 118
        b.append(f'<path d="M972 {y} H1004" stroke="{FIELD}" stroke-width="2.5"/>')

    b.append(card(1216, 360, 312, 128, "REST API", [
        "The dashboard and webhooks", "read and write through it"]))
    b.append(arrow("M1116 424 H1212", both=True))
    b.append(card(1216, 190, 312, 134, "Web dashboard (React)", [
        "Owner, supervisor, operator", "Savings and carbon reports",
        "ADEETIE loan pack"]))
    b.append(arrow("M1372 328 V356", both=True))
    b.append(card(1216, 524, 312, 172, "WhatsApp alerts", [
        "English and Hindi", "Supervisor replies 1, 2 or 3",
        "Operator replies when done", "In-app preview by default",
        "Optional: Cloud API or Kapso"]))
    b.append(arrow("M1372 492 V520", both=True))

    # Data in from the plant, actions back to it.
    b.append(arrow("M364 234 H476"))
    b.append(text(416, 222, "in-process", 14, LICHEN, 500, "middle"))
    b.append(arrow("M354 854 H424 V262 H476", LICHEN, True))
    b.append(arrow("M726 868 V968 H30 V276 H68", MOLTEN))
    b.append(text(726 + 20, 960, "approved actions change how the plant runs", 16, FOREST, 600))

    b.append(text(1216, 760, "Solid line: hosted demo", 15, LICHEN))
    b.append(text(1216, 786, "Dashed line: local edge path", 15, LICHEN))
    b.append(text(1216, 812, "Orange line: feedback loop", 15, LICHEN))
    return document(1600, 1000, "UrjaNetra solution architecture",
                    "A working prototype in one Docker container. All plant data is simulated.", "".join(b))


def phase(x, y, w, h, name, who, steps) -> str:
    parts = [
        rect(x, y, w, h),
        f'<path d="M{x} {y + 14} a14 14 0 0 1 14-14 H{x + w - 14} a14 14 0 0 1 14 14 V{y + 62} H{x} Z" fill="{FOREST}"/>',
        text(x + 24, y + 40, name, 24, PAPER, 700, head=True),
        text(x + w - 24, y + 39, who, 15, "#cfe0d4", 500, "end"),
    ]
    cursor = y + 100
    for number, lines in steps:
        parts.append(badge(x + 36, cursor - 6, number, FIELD))
        for line in lines:
            parts.append(text(x + 62, cursor, line, 17))
            cursor += 23
        cursor += 20
    return "".join(parts)


def loop() -> str:
    b = []
    b.append(phase(48, 130, 560, 262, "1. Sense", "Plant and ingestion", [
        (1, ["One-minute power readings, furnace heats", "and shift production arrive."]),
        (2, ["They become energy per tonne and", "15-minute values."]),
    ]))
    b.append(phase(992, 130, 560, 262, "2. Think", "Models and rules", [
        (3, ["A waste or fault is found, with its kWh", "and ₹ per day and the evidence."]),
        (4, ["Hard limits are checked: metal chemistry,", "delivery dates, demand limit, safety."]),
    ]))
    b.append(phase(992, 510, 560, 374, "3. Act", "Supervisor and operator", [
        (5, ["The supervisor gets the recommendation", "on the dashboard and WhatsApp."]),
        (6, ["They approve, reject with a reason,", "or decide later."]),
        (7, ["The operator gets the work instruction", "in English or Hindi."]),
        (8, ["The operator replies Done. The time is", "recorded and the change takes effect."]),
    ]))
    b.append(phase(48, 510, 560, 374, "4. Verify", "Measurement and verification", [
        (9, ["New readings are compared with the", "adjusted baseline."]),
        (10, ["Guardrails: output at least 98% of plan,", "rejects within 1 point of normal."]),
        (11, ["Holds: the day's saving is counted."]),
        (12, ["Drifts: nothing is counted and a revert", "is proposed."]),
    ]))
    b.append(arrow("M612 250 H982", width=4))
    b.append(arrow("M1272 396 V500", width=4))
    b.append(arrow("M988 710 H618", width=4))
    b.append(arrow("M328 506 V402", width=4))
    b.append(text(800, 236, "readings and KPIs", 16, LICHEN, 500, "middle"))
    b.append(text(1286, 456, "checked recommendation", 16, LICHEN, 500))
    b.append(text(800, 696, "new readings after the change", 16, LICHEN, 500, "middle"))
    b.append(text(342, 456, "the next window", 16, LICHEN, 500))

    b.append(rect(640, 322, 320, 150, FOREST, FOREST, 18))
    for i, line in enumerate(["A saving counts only", "when output and", "quality hold."]):
        b.append(text(800, 369 + 32 * i, line, 21, PAPER, 600, "middle", head=True))
    b.append(arrow("M612 570 H800 V540 H984", BRICK, True))
    b.append(text(800, 525, "Drifts: revert goes to the supervisor", 16, BRICK, 600, "middle"))
    return document(1600, 932, "How UrjaNetra saves energy and proves it",
                    "Sense, think, act and verify. Demonstrated on a simulated foundry.", "".join(b))


if __name__ == "__main__":
    for name, svg in (("architecture", architecture()), ("loop", loop())):
        (HERE / f"{name}.svg").write_text(svg, encoding="utf-8")
