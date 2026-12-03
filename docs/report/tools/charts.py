"""The charts of the manual and the report (step "charts"), drawn as SVG.

Every number comes from a file, never from this code:
- the load tests: var/perf/*.json (named in contents.PERF_FILES), summarised in
  docs/report/data/measurements.json so the charts can be drawn again on a PC
  without those files;
- the models' accuracy: the stored evaluations in
  4-ai-intelligence-layer/model-registry/evaluations;
- the API run: docs/report/data/api-run.json, written by step "api";
- the test counts: contents.TEST_COUNTS (from the development log).

Static pictures for the PDF and the web page: one light theme, values written
next to the marks, and the numbers also in tables in the manual.
"""

from __future__ import annotations

import html
import json
import math
from pathlib import Path

# Colours: the validated reference palette (categorical slots 1-3, chart ink).
SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK2 = "#52514e"
MUTED = "#898781"
GRID = "#e1e0d9"
AXIS = "#c3c2b7"
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
FONT = "'Segoe UI', system-ui, sans-serif"

WIDTH = 900
LABEL_W = 330
RIGHT_W = 120
ROW_H = 36

MODULE_LABELS = {
    "unet_segmentation": "Prostate and lesion outline (U-Net)",
    "resnet50_imaging": "MRI classifier (ResNet-50)",
    "ann_clinical": "Clinical values (ANN)",
    "patch_cnn_mil_histopathology": "Biopsy slides (Patch-CNN + MIL)",
    "xgboost_fusion": "Combined result (XGBoost)",
}
MODULE_ORDER = list(MODULE_LABELS)


# --- data ----------------------------------------------------------------------


def _phase17(j: dict, name: str) -> dict:
    return {
        "file": name,
        "mainRps": j["main"]["requestsPerSecond"],
        "mainP95": j["main"]["byRequest"]["all"]["p95"],
        "stressRps": j["stress"]["requestsPerSecond"],
        "stressP95": j["stress"]["byRequest"]["all"]["p95"],
        "aiOneASecondP95": j["aiUnderLoad"]["endToEndMs"]["p95"],
        "aiBurstP95": j["aiBurst"]["endToEndMs"]["p95"],
        "syncPerPhoneP50": j["syncStress"]["first"]["p50"],
        "signInsP95": j["login"]["p95"],
    }


def _burst(j: dict, name: str) -> dict:
    rush = j["rush"]

    def server_seconds(a: dict) -> float:
        from datetime import datetime

        s = a["server"]
        start = datetime.fromisoformat(s["startedAt"].replace("Z", "+00:00"))
        end = datetime.fromisoformat(s["finishedAt"].replace("Z", "+00:00"))
        return round((end - start).total_seconds(), 1)

    return {
        "file": name,
        "users": rush["users"],
        "allSignedInSeconds": rush["allSignedInSeconds"],
        "signInP50": rush["login"]["p50"],
        "signInP95": rush["login"]["p95"],
        "firstRequest": {k: rush["firstRequestAfterSignIn"][k] for k in ("p50", "p95", "max")},
        "readinessDuring": {k: rush["readinessCheckDuringRush"][k] for k in ("p95", "max", "errors")},
        "analysesServerSeconds": [server_seconds(a) for a in j["analyses"]],
    }


def refresh_measurements(root: Path, perf_files: dict[str, str], data_file: Path) -> dict:
    """Copies the figures of the named result files into data_file when they are here."""
    data = json.loads(data_file.read_text(encoding="utf8")) if data_file.exists() else {}
    for key, name in perf_files.items():
        path = root / "var" / "perf" / name
        if not path.exists():
            continue
        j = json.loads(path.read_text(encoding="utf8"))
        data[key] = _burst(j, name) if "rush" in j else _phase17(j, name)
    missing = [k for k in perf_files if k not in data]
    if missing:
        raise FileNotFoundError(
            f"No figures for {', '.join(missing)}: the files in var/perf are not here and "
            f"{data_file.name} does not have them."
        )
    data_file.parent.mkdir(parents=True, exist_ok=True)
    data_file.write_text(json.dumps(data, indent=1) + "\n", encoding="utf8", newline="\n")
    return data


def evaluations(folder: Path) -> list[dict]:
    rows = []
    for path in sorted(folder.glob("*.json")):
        e = json.loads(path.read_text(encoding="utf8"))
        rows.append(e)
    rows.sort(key=lambda e: MODULE_ORDER.index(e["model"]) if e["model"] in MODULE_ORDER else 99)
    return rows


# --- drawing helpers ---------------------------------------------------------------


def esc(s: object) -> str:
    return html.escape(str(s), quote=True)


def text(x: float, y: float, s: str, *, size: int = 13, fill: str = INK2, anchor: str = "start",
         weight: int = 400) -> str:
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" '
            f'font-weight="{weight}" font-family="{FONT}">{esc(s)}</text>')


def line(x1: float, y1: float, x2: float, y2: float, stroke: str, width: float = 1, dash: str = "") -> str:
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{stroke}" '
            f'stroke-width="{width}"{d}/>')


def marker(x: float, y: float, colour: str, shape: str = "circle") -> str:
    ring = f'stroke="{SURFACE}" stroke-width="2"'
    if shape == "square":
        return f'<rect x="{x - 5:.1f}" y="{y - 5:.1f}" width="10" height="10" rx="1.5" fill="{colour}" {ring}/>'
    if shape == "diamond":
        return (f'<path d="M{x:.1f} {y - 6.5:.1f} L{x + 6.5:.1f} {y:.1f} L{x:.1f} {y + 6.5:.1f} '
                f'L{x - 6.5:.1f} {y:.1f} Z" fill="{colour}" {ring}/>')
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5.5" fill="{colour}" {ring}/>'


class Scale:
    def __init__(self, lo: float, hi: float, x0: float, x1: float, log: bool = False) -> None:
        self.lo, self.hi, self.x0, self.x1, self.log = lo, hi, x0, x1, log

    def __call__(self, v: float) -> float:
        if self.log:
            v = max(v, self.lo)
            t = (math.log10(v) - math.log10(self.lo)) / (math.log10(self.hi) - math.log10(self.lo))
        else:
            t = (v - self.lo) / (self.hi - self.lo)
        return self.x0 + t * (self.x1 - self.x0)


def axis(scale: Scale, ticks: list[tuple[float, str]], top: float, bottom: float) -> str:
    out = []
    for value, label in ticks:
        x = scale(value)
        out.append(line(x, top, x, bottom, GRID))
        out.append(text(x, bottom + 18, label, size=12, fill=MUTED, anchor="middle"))
    out.append(line(scale.x0, bottom, scale.x1, bottom, AXIS))
    return "".join(out)


def legend(items: list[tuple[str, str, str]], y: float, x: float = 8) -> str:
    out = []
    for colour, shape, label in items:
        out.append(marker(x + 6, y - 4, colour, shape))
        out.append(text(x + 18, y, label, size=13, fill=INK))
        x += 26 + 7.2 * len(label)
    return "".join(out)


def ms(v: float) -> str:
    if v >= 1000:
        s = v / 1000
        return f"{s:,.1f} s" if s < 100 else f"{s:,.0f} s"
    return f"{v:,.0f} ms"


def svg(height: float, inner: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height:.0f}" '
            f'viewBox="0 0 {WIDTH} {height:.0f}" role="img"><rect width="100%" height="100%" fill="{SURFACE}"/>'
            f"{inner}</svg>")


def dumbbell(rows: list[tuple[str, float, float]], scale: Scale, ticks: list[tuple[float, str]],
             fmt, before: tuple[str, str], after: tuple[str, str], top: float = 34,
             with_legend: bool = True) -> tuple[str, float]:
    """One row per measure: the first value (orange circle) to the second (blue square)."""
    out = [legend([(ORANGE, "circle", before[1]), (BLUE, "square", after[1])], 18)] if with_legend else []
    if not with_legend:
        top = 0
    y0 = top + 14
    for i, (label, a, b) in enumerate(rows):
        y = y0 + i * ROW_H + ROW_H / 2
        out.append(text(LABEL_W - 14, y + 4.5, label, size=13, fill=INK, anchor="end"))
    bottom = y0 + len(rows) * ROW_H
    out.insert(0, axis(scale, ticks, y0, bottom))
    for i, (label, a, b) in enumerate(rows):
        y = y0 + i * ROW_H + ROW_H / 2
        xa, xb = scale(a), scale(b)
        out.append(line(xa, y, xb, y, AXIS, 2))
        out.append(marker(xa, y, ORANGE, "circle"))
        out.append(marker(xb, y, BLUE, "square"))
        left_first = xa <= xb
        out.append(text(xa + (-11 if left_first else 11), y + 4.5, fmt(a), size=12,
                        anchor="end" if left_first else "start"))
        out.append(text(xb + (11 if left_first else -11), y + 4.5, fmt(b), size=12, fill=INK, weight=600,
                        anchor="start" if left_first else "end"))
    return "".join(out), bottom + 30


# --- the charts -------------------------------------------------------------------


def chart_speed(d: dict) -> tuple[str, str, str]:
    sep, dec = d["september"], d["december"]
    rows = [
        ("Main run: 500 users, ~99 requests a second", sep["mainP95"], dec["mainP95"]),
        ("Stress: 500 users acting every second", sep["stressP95"], dec["stressP95"]),
        ("AI analysis, one a second (pipeline)", sep["aiOneASecondP95"], dec["aiOneASecondP95"]),
        ("20 AI analyses at the same moment", sep["aiBurstP95"], dec["aiBurstP95"]),
        ("Sync: 100 phones × 20 changes (median)", sep["syncPerPhoneP50"], dec["syncPerPhoneP50"]),
        ("500 sign-ins, 25 at a time", sep["signInsP95"], dec["signInsP95"]),
    ]
    scale = Scale(10, 100_000, LABEL_W, WIDTH - RIGHT_W, log=True)
    ticks = [(10, "10 ms"), (100, "100 ms"), (1000, "1 s"), (10_000, "10 s"), (100_000, "100 s")]
    body, h = dumbbell(rows, scale, ticks, ms, ("a", "28 September 2026 (databases in Docker)"),
                       ("b", "2 December 2026 (databases installed on the PC)"))
    title = "The same load test, before and after the databases moved"
    sub = ("Time for 95% of requests (P95), except sync (median time per phone). "
           "Logarithmic scale: each grid line is ten times the one before. Lower is faster.")
    note = f"Source: var/perf/{sep['file']} and var/perf/{dec['file']} (npm run perf)."
    return title, sub, svg(h, body) + note_html(note)


def chart_rush(d: dict) -> tuple[str, str, str]:
    a, b = d["rush_before"], d["rush_after"]
    secs = Scale(0, 150, LABEL_W, WIDTH - RIGHT_W)
    rows1 = [
        ("Half the people signed in (P50)", a["signInP50"] / 1000, b["signInP50"] / 1000),
        ("95% signed in (P95)", a["signInP95"] / 1000, b["signInP95"] / 1000),
        ("Everyone signed in", a["allSignedInSeconds"], b["allSignedInSeconds"]),
    ]
    part1, h1 = dumbbell(rows1, secs, [(0, "0 s"), (30, "30 s"), (60, "60 s"), (90, "90 s"), (120, "120 s"),
                                       (150, "150 s")], lambda v: f"{v:.0f} s",
                         ("a", "First run"), ("b", "After the fix (ConcurrencyGate)"))
    log = Scale(5, 20_000, LABEL_W, WIDTH - RIGHT_W, log=True)
    rows2 = [
        ("First request after signing in: P50", a["firstRequest"]["p50"], b["firstRequest"]["p50"]),
        ("First request after signing in: P95", a["firstRequest"]["p95"], b["firstRequest"]["p95"]),
        ("First request after signing in: slowest", a["firstRequest"]["max"], b["firstRequest"]["max"]),
    ]
    part2, h2 = dumbbell(rows2, log, [(10, "10 ms"), (100, "100 ms"), (1000, "1 s"), (10_000, "10 s")], ms,
                         ("a", "First run"), ("b", "After the fix (ConcurrencyGate)"), with_legend=False)
    title = f"{a['users']:,} sign-ins at the same moment, during two AI analyses"
    sub = ("Top: seconds from the rush until people were signed in. Bottom: how long the first request "
           "after signing in took (logarithmic scale). All sign-ins worked in both runs.")
    note = f"Source: var/perf/{a['file']} and var/perf/{b['file']} (login-burst.perf-spec.ts)."
    return title, sub, svg(h1, part1) + svg(h2, part2) + note_html(note)


def chart_auc(evals: list[dict]) -> tuple[str, str, str]:
    rows = []
    for e in evals:
        label = MODULE_LABELS.get(e["model"], e["model"])
        o = e["overall"]
        if e.get("withoutMri"):
            first = "with PI-RADS" if e["model"] == "ann_clinical" else "with MRI"
            second = "without PI-RADS" if e["model"] == "ann_clinical" else "without MRI"
            rows.append((f"{label}, {first}", o["auc"], o.get("auc95ci")))
            w = e["withoutMri"]
            rows.append((f"{label}, {second}", w["auc"], w.get("auc95ci")))
        else:
            rows.append((label, o["auc"], o.get("auc95ci")))
    scale = Scale(0.5, 1.0, LABEL_W + 30, WIDTH - RIGHT_W - 40)
    y0 = 20
    out = [axis(scale, [(v / 10, f"{v / 10:.1f}") for v in range(5, 11)], y0, y0 + len(rows) * ROW_H)]
    out.append(line(scale(0.5), y0, scale(0.5), y0 + len(rows) * ROW_H, MUTED, 1.5, "4 3"))
    for i, (label, auc, ci) in enumerate(rows):
        y = y0 + i * ROW_H + ROW_H / 2
        out.append(text(LABEL_W + 16, y + 4.5, label, size=13, fill=INK, anchor="end"))
        if ci:
            out.append(line(scale(ci[0]), y, scale(ci[1]), y, BLUE, 2))
            for c in ci:
                out.append(line(scale(c), y - 6, scale(c), y + 6, BLUE, 2))
        out.append(marker(scale(auc), y, BLUE))
        rng = f" ({ci[0]:.2f}-{ci[1]:.2f})" if ci else ""
        out.append(text(scale(ci[1] if ci else auc) + 10, y + 4.5, f"{auc:.2f}{rng}", size=12, fill=INK))
    bottom = y0 + len(rows) * ROW_H
    out.append(text(scale(0.5) + 6, bottom - 6, "0.5 = chance", size=11, fill=MUTED))
    title = "How accurate the five trained models are (AUC, with its 95% range)"
    sub = ("Out-of-fold cross-validation on public data: PI-CAI, 1,500 MRI exams from three Dutch hospitals; "
           "PANDA, 10,614 biopsy slides from two laboratories (grade group 2 or higher). "
           "Not yet tested on patients or scanners in Zambia.")
    note = "Source: 4-ai-intelligence-layer/model-registry/evaluations/*.json (the owner's notebooks' stored results)."
    return title, sub, svg(bottom + 34, "".join(out)) + note_html(note)


def chart_hospitals(evals: list[dict]) -> tuple[str, str, str]:
    rows = [e for e in evals if e.get("byGroup", {}).get("hospital")]
    hospitals = sorted({h for e in rows for h in e["byGroup"]["hospital"]})
    styles = list(zip([BLUE, ORANGE, AQUA], ["circle", "square", "diamond"]))
    cases = {h: rows[0]["byGroup"]["hospital"][h]["cases"] for h in hospitals}
    items = [(c, s, f"{h} ({cases[h]:,} exams)") for h, (c, s) in zip(hospitals, styles)]
    scale = Scale(0.5, 1.0, LABEL_W + 30, WIDTH - RIGHT_W)
    y0 = 48
    out = [legend(items, 18, LABEL_W + 30)]
    out.append(axis(scale, [(v / 10, f"{v / 10:.1f}") for v in range(5, 11)], y0, y0 + len(rows) * ROW_H))
    for i, e in enumerate(rows):
        y = y0 + i * ROW_H + ROW_H / 2
        label = MODULE_LABELS.get(e["model"], e["model"])
        if e.get("withoutMri"):
            label += ", with PI-RADS" if e["model"] == "ann_clinical" else ", with MRI"
        out.append(text(LABEL_W + 16, y + 4.5, label, size=13, fill=INK, anchor="end"))
        values = [e["byGroup"]["hospital"][h]["auc"] for h in hospitals]
        out.append(line(scale(min(values)), y, scale(max(values)), y, AXIS, 2))
        for h, (colour, shape) in zip(hospitals, styles):
            out.append(marker(scale(e["byGroup"]["hospital"][h]["auc"]), y, colour, shape))
        spread = max(values) - min(values)
        out.append(text(scale(max(values)) + 12, y + 4.5, f"spread {spread:.2f}", size=12, fill=INK2))
    bottom = y0 + len(rows) * ROW_H
    title = "The same models, hospital by hospital (AUC)"
    sub = ("A spread above 0.05 makes the report say \"interpret with care\". The PCNN exams scored lowest "
           "for every model; how the models do on Zambian scanners is not known yet.")
    note = "Source: byGroup.hospital in 4-ai-intelligence-layer/model-registry/evaluations/*.json."
    return title, sub, svg(bottom + 34, "".join(out)) + note_html(note)


def chart_bars(rows: list[tuple[str, float, str]], title: str, sub: str, note: str, unit,
               group_of=None, row_h: int = 22, label_w: int = LABEL_W + 60) -> tuple[str, str, str]:
    top = max(v for _, v, _ in rows)
    power = 10 ** math.floor(math.log10(top))
    step = next(power * m for m in (0.1, 0.2, 0.25, 0.5, 1, 2, 2.5, 5, 10) if top / (power * m) <= 5)
    hi = math.ceil(top / step) * step
    scale = Scale(0, hi, label_w, WIDTH - RIGHT_W)
    out, y, last_group = [], 10.0, None
    bars = []
    for label, value, extra in rows:
        group = group_of(label) if group_of else None
        if group and group != last_group:
            y += 8
            out.append(text(12, y + 14, group, size=13, fill=INK, weight=600))
            y += 22
            last_group = group
        bars.append((y, label, value, extra))
        y += row_h
    bottom = y + 4
    out.insert(0, axis(scale, [(step * k, unit(step * k)) for k in range(round(hi / step) + 1)], 10, bottom))
    for y, label, value, extra in bars:
        name = label.split(" | ", 1)[-1]
        out.append(text(label_w - 10, y + row_h / 2 + 4.5, name, size=12.5, fill=INK, anchor="end"))
        w = max(scale(value) - scale(0), 2)
        out.append(f'<rect x="{scale(0):.1f}" y="{y + 4:.1f}" width="{w:.1f}" height="{row_h - 8}" rx="3" '
                   f'fill="{BLUE}"/>')
        out.append(text(scale(0) + w + 8, y + row_h / 2 + 4.5, f"{unit(value)}{extra}", size=12, fill=INK2))
    return title, sub, svg(bottom + 34, "".join(out)) + note_html(note)


def chart_api(api: dict) -> tuple[str, str, str]:
    rows = [(f"{r['folder']} | {r['name']}", r["ms"], f"  ({r['status']})") for r in api["requests"]]
    title = f"Postman collection run with Newman: {api['requests_total']} requests, {api['assertions_total']} checks"
    failed = api["assertions_failed"]
    sub = (f"{api['date_long']}, against the system on this PC with the trained models. "
           f"{'All checks passed' if failed == 0 else f'{failed} checks failed'}; the whole run took "
           f"{api['seconds']:.1f} s. The status the API answered is in brackets: the security checks expect a refusal.")
    note = "Source: docs/report/data/api-run.json (step api: Newman with the collection in 2-api-gateway/collections)."
    return chart_bars(rows, title, sub, note, lambda v: f"{v:,.0f} ms",
                      group_of=lambda label: label.split(" | ", 1)[0])


def chart_tests(counts: list[tuple[str, int, str]]) -> tuple[str, str, str]:
    rows = [(name, n, f"   ({date})") for name, n, date in counts]
    total = sum(n for _, n, _ in counts)
    title = f"Automated tests: {total:,} in all"
    sub = ("Each part's tests at its latest full run (its date is in brackets). Every run passed; the AI service "
           "also skips 1 test that would call the paid Claude service.")
    note = "Source: the quality gate's output, recorded in docs/development-log.md."
    return chart_bars(rows, title, sub, note, lambda v: f"{v:,.0f}", row_h=30, label_w=LABEL_W)


def note_html(note: str) -> str:
    return f'<p class="note">{esc(note)}</p>'


def page(title: str, sub: str, body: str) -> str:
    css = (
        "*{box-sizing:border-box}body{margin:0;background:#ececea;font-family:" + FONT + "}"
        ".win{width:" + str(WIDTH + 48) + "px;margin:0;padding:22px 24px 14px;background:" + SURFACE + ";"
        "border:1px solid rgba(11,11,11,.10);border-radius:12px}"
        "h1{margin:0 0 4px;font-size:19px;font-weight:600;color:" + INK + "}"
        ".sub{margin:0 0 14px;font-size:13.5px;line-height:1.45;color:" + INK2 + "}"
        "svg{display:block}.note{margin:6px 0 0;font-size:11.5px;color:" + MUTED + "}"
    )
    return (f'<!doctype html><meta charset="utf-8"><style>{css}</style><body><div class="win">'
            f'<h1>{esc(title)}</h1><p class="sub">{esc(sub)}</p>{body}</div></body>')


def build(root: Path, perf_files: dict[str, str], test_counts, data_dir: Path) -> dict[str, tuple[str, list[str]]]:
    """name -> (page HTML, the SVGs in it) for every chart that has its data."""
    measurements = refresh_measurements(root, perf_files, data_dir / "measurements.json")
    evals = evaluations(root / "4-ai-intelligence-layer" / "model-registry" / "evaluations")
    charts = {
        "chart-speed": chart_speed(measurements),
        "chart-rush": chart_rush(measurements),
        "chart-model-auc": chart_auc(evals),
        "chart-model-hospitals": chart_hospitals(evals),
        "chart-tests": chart_tests(test_counts),
    }
    api_file = data_dir / "api-run.json"
    if api_file.exists():
        charts["chart-api"] = chart_api(json.loads(api_file.read_text(encoding="utf8")))
    out = {}
    for name, (title, sub, body) in charts.items():
        svgs = [s + "</svg>" for s in body.split("</svg>")[:-1]]
        out[name] = (page(title, sub, body), svgs)
    return out
