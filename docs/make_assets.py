"""Draws the README pictures.  Usage:  python docs/make_assets.py"""
from pathlib import Path

OUT = Path(__file__).parent / "assets"
FONT = "font-family='Segoe UI,Helvetica,Arial,sans-serif'"
NAVY, BLUE, TEAL, GREEN, AMBER, PURPLE = "#0f1f3d", "#2f6fb0", "#1c9c9c", "#2e9e6b", "#d98e04", "#7a5fb5"


def text(x, y, body, size=16, fill="#fff", weight=400, anchor="middle"):
    return f"<text x='{x}' y='{y}' {FONT} font-size='{size}' fill='{fill}' font-weight='{weight}' text-anchor='{anchor}'>{body}</text>"


def box(x, y, w, h, fill, rx=12, extra=""):
    return f"<rect x='{x}' y='{y}' width='{w}' height='{h}' rx='{rx}' fill='{fill}' {extra}/>"


def save(name, w, h, body):
    OUT.mkdir(exist_ok=True)
    head = (f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {w} {h}'><style>"
            ".flow{stroke-dasharray:7 7;animation:f 1s linear infinite}@keyframes f{to{stroke-dashoffset:-14}}"
            ".pulse{animation:p 2.4s ease-in-out infinite}@keyframes p{50%{opacity:.35}}</style>")
    (OUT / name).write_text(head + body + "</svg>", encoding="utf-8")


def title_bar():
    b = (f"<defs><linearGradient id='g' x1='0' x2='1'><stop offset='0' stop-color='{NAVY}'/>"
         f"<stop offset='1' stop-color='{BLUE}'/></linearGradient></defs>" + box(0, 0, 1000, 210, "url(#g)", 18))
    for i, (x, y) in enumerate([(70, 45), (125, 160), (880, 50), (935, 150), (835, 175)]):
        b += f"<circle class='pulse' style='animation-delay:{i * .4}s' cx='{x}' cy='{y}' r='9' fill='#8fd0ff'/>"
    b += "<path class='flow' d='M70 45L125 160M880 50L935 150L835 175' stroke='#8fd0ff' stroke-width='2' fill='none'/>"
    b += text(500, 82, "Enterprise Multi-Agent", 38, weight=700) + text(500, 128, "Business Intelligence Platform", 34, "#bfe0ff", 600)
    b += text(500, 172, "Upload data · Agents analyse · You approve · Export the report", 17, "#dcebfa")
    save("title_bar.svg", 1000, 210, b)


def stat_cards():
    b = ""
    cards = [("7", "AI agents", BLUE), ("9", "dashboard pages", TEAL), ("57", "backend tests passing", GREEN),
             ("93%", "backend test coverage", PURPLE)]
    for i, (number, label, colour) in enumerate(cards):
        x = 10 + i * 248
        b += box(x, 8, 232, 112, colour) + text(x + 116, 68, number, 44, weight=700) + text(x + 116, 100, label, 15)
    save("stat_cards.svg", 1000, 128, b)


def arrow(d):
    return f"<path class='flow' d='{d}' stroke='#7b8794' stroke-width='2.5' fill='none' marker-end='url(#a)'/>"


MARKER = ("<defs><marker id='a' viewBox='0 0 10 10' refX='9' refY='5' markerWidth='6' markerHeight='6' orient='auto'>"
          "<path d='M0 0L10 5L0 10z' fill='#7b8794'/></marker></defs>")


def node(x, y, w, title, sub, colour):
    return box(x, y, w, 70, colour) + text(x + w / 2, y + 31, title, 17, weight=700) + text(x + w / 2, y + 53, sub, 12)


def architecture():
    b = MARKER + box(0, 0, 1000, 340, "#f6f8fb", 16)
    b += node(30, 40, 220, "React dashboard", "Vite + TypeScript · :5173", BLUE)
    b += node(390, 40, 220, "FastAPI backend", "JWT, roles, files · :8000", NAVY)
    b += node(750, 40, 220, "PostgreSQL 16", "data, job queue, checkpoints", TEAL)
    b += node(750, 230, 220, "Worker", "LangGraph workflow", PURPLE)
    b += node(390, 230, 220, "Model server", "Ollama or compatible API", AMBER)
    b += node(30, 230, 220, "Reports", "PDF · DOCX · HTML", GREEN)
    b += arrow("M250 75H386") + arrow("M610 75H746") + arrow("M860 110V226") + arrow("M750 265H614")
    b += arrow("M390 100L220 226")
    b += text(318, 64, "REST", 12, "#52606d") + text(680, 64, "SQL", 12, "#52606d")
    b += text(878, 175, "claims jobs", 12, "#52606d", anchor="start") + text(682, 254, "prompts", 12, "#52606d")
    save("architecture.svg", 1000, 340, b)


def workflow():
    b = MARKER + box(0, 0, 1000, 260, "#f6f8fb", 16)
    b += node(15, 95, 120, "Security", "screens request", NAVY) + node(170, 95, 135, "Orchestrator", "makes the plan", BLUE)
    b += node(340, 30, 135, "Data analyst", "computed figures", TEAL) + node(340, 160, 135, "Research", "documents, web", TEAL)
    b += node(510, 95, 120, "Strategy", "recommends", PURPLE) + node(665, 95, 120, "Reviewer", "checks numbers", AMBER)
    b += node(820, 95, 165, "Report + you", "approve and export", GREEN)
    b += arrow("M135 130H166") + arrow("M305 115L336 75") + arrow("M305 145L336 185")
    b += arrow("M475 65L512 93") + arrow("M475 195L512 167") + arrow("M630 130H661") + arrow("M785 130H816")
    b += arrow("M715 165C715 245 590 250 570 169") + text(660, 248, "send back if a check fails", 12, "#52606d")
    save("workflow.svg", 1000, 260, b)


def divider():
    save("divider.svg", 1000, 12, f"<path class='flow' d='M10 6H990' stroke='{BLUE}' stroke-width='3' opacity='.55'/>")


if __name__ == "__main__":
    for draw in (title_bar, stat_cards, architecture, workflow, divider):
        draw()
    print("Pictures written to", OUT)
