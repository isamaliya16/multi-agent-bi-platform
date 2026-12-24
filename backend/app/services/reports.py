import base64
import io

from docx import Document as Docx
from docx.shared import Inches
from jinja2 import Environment

def num(value) -> str:
    if value is None:
        return ""
    if isinstance(value, (int, float)):
        return f"{value:,.0f}" if float(value).is_integer() else f"{value:,.2f}"
    return str(value)


ENV = Environment(autoescape=True)
ENV.filters["num"] = num
TEMPLATE = ENV.from_string("""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>{{ r.title }}</title><style>
@page { size: A4; margin: 18mm; }
body { font-family: Helvetica, Arial, sans-serif; color: #1c2430; font-size: 11pt; line-height: 1.45; max-width: 820px; margin: auto; }
h1 { font-size: 20pt; } h2 { font-size: 14pt; border-bottom: 1px solid #d8dde5; padding-bottom: 3px; margin-top: 22px; }
table { border-collapse: collapse; width: 100%; margin: 8px 0 14px; font-size: 9.5pt; }
th, td { border: 1px solid #d8dde5; padding: 4px 7px; text-align: left; vertical-align: top; overflow-wrap: anywhere; }
th { background: #f4f6f9; } img { max-width: 100%; } .muted { color: #5b6675; font-size: 9pt; }
.draft { border: 1px solid #b7791f; color: #8a5a10; padding: 6px 10px; }
</style></head><body>
{% if draft %}<p class="draft">DRAFT: not approved for publication.</p>{% endif %}
<h1>{{ r.title }}</h1><p class="muted">{{ r.objective }} &middot; Generated {{ r.generated }}</p>
<h2>Executive summary</h2><p>{{ r.summary }}</p><ul>{% for k in r.key_points %}<li>{{ k }}</li>{% endfor %}</ul>
{% if r.findings %}<h2>Findings</h2><ul>{% for f in r.findings %}<li>{% if f.is_hypothesis %}<b>Hypothesis:</b> {% endif %}{{ f.statement }} <span class="muted">[{{ f.evidence_ids|join(", ") }}]</span></li>{% endfor %}</ul>{% endif %}
{% if r.metrics %}<h2>Key figures</h2><table><tr><th>ID</th><th>Measure</th><th>Value</th></tr>
{% for m in r.metrics %}<tr><td>{{ m.id }}</td><td>{{ m.label }}</td><td>{{ m.value|num }}{{ m.unit }}</td></tr>{% endfor %}</table>{% endif %}
{% for c in r.charts %}<img src="{{ c.image }}" alt="{{ c.title }}">{% endfor %}
{% for t in r.tables %}<h3>{{ t.title }}</h3><table><tr>{% for c in t.columns %}<th>{{ c }}</th>{% endfor %}</tr>
{% for row in t.rows %}<tr>{% for c in row %}<td>{{ c|num }}</td>{% endfor %}</tr>{% endfor %}</table>{% endfor %}
{% if r.recommendations %}<h2>Recommendations and action plan</h2>
{% for x in r.recommendations %}<h3>{{ loop.index }}. {{ x.solution }}</h3><table>
<tr><th>Problem</th><td>{{ x.problem }}</td></tr><tr><th>Evidence</th><td>{{ x.evidence_ids|join(", ") }}</td></tr>
<tr><th>Expected impact</th><td>{{ x.expected_impact }}</td></tr><tr><th>Difficulty</th><td>{{ x.difficulty }}</td></tr>
<tr><th>Risks</th><td>{{ x.risks }}</td></tr><tr><th>Priority</th><td>{{ x.priority }}</td></tr></table>{% endfor %}{% endif %}
<h2>Limitations and assumptions</h2><ul>{% for l in r.limitations %}<li>{{ l }}</li>{% else %}<li>None recorded. Findings still depend on the accuracy of the source files.</li>{% endfor %}</ul>
{% if r.sources %}<h2>Sources</h2><table><tr><th>ID</th><th>Source</th></tr>{% for s in r.sources %}<tr><td>{{ s.id }}</td><td>{{ s.source }}</td></tr>{% endfor %}</table>{% endif %}
<p class="muted">Figures are computed from the source files. Narrative text is AI-assisted and should be checked before decisions are made.</p>
</body></html>""")


def to_html(content: dict, draft: bool) -> str:
    return TEMPLATE.render(r=content, draft=draft)


def to_pdf(html: str) -> bytes:
    from weasyprint import HTML
    from weasyprint.urls import URLFetcher

    class DataOnly(URLFetcher):
        def fetch(self, url, headers=None):
            if not url.startswith("data:"):
                raise ValueError("external resources are not allowed in reports")
            return super().fetch(url, headers)

    return HTML(string=html, url_fetcher=DataOnly()).write_pdf()


def to_docx(r: dict, draft: bool) -> bytes:
    d = Docx()
    if draft:
        d.add_paragraph("DRAFT: not approved for publication.")
    d.add_heading(r["title"], 0)
    d.add_paragraph(f"{r['objective']} (generated {r['generated']})")
    d.add_heading("Executive summary", 1)
    d.add_paragraph(r["summary"])
    for k in r["key_points"]:
        d.add_paragraph(k, style="List Bullet")

    def table(columns, rows):
        t = d.add_table(rows=1, cols=len(columns), style="Light Grid Accent 1")
        for cell, value in zip(t.rows[0].cells, columns):
            cell.text = str(value)
        for values in rows:
            for cell, value in zip(t.add_row().cells, values):
                cell.text = num(value)

    if r["findings"]:
        d.add_heading("Findings", 1)
        for f in r["findings"]:
            prefix = "Hypothesis: " if f["is_hypothesis"] else ""
            d.add_paragraph(f"{prefix}{f['statement']} [{', '.join(f['evidence_ids'])}]", style="List Bullet")
    if r["metrics"]:
        d.add_heading("Key figures", 1)
        table(["ID", "Measure", "Value"], [[x["id"], x["label"], num(x["value"]) + x["unit"]] for x in r["metrics"]])
    for c in r["charts"]:
        d.add_picture(io.BytesIO(base64.b64decode(c["image"].split(",", 1)[1])), width=Inches(6))
    for t in r["tables"]:
        d.add_heading(t["title"], 2)
        table(t["columns"], t["rows"])
    if r["recommendations"]:
        d.add_heading("Recommendations and action plan", 1)
        for i, x in enumerate(r["recommendations"], 1):
            d.add_heading(f"{i}. {x['solution']}", 2)
            table(["Item", "Detail"], [["Problem", x["problem"]], ["Evidence", ", ".join(x["evidence_ids"])],
                                       ["Expected impact", x["expected_impact"]], ["Difficulty", x["difficulty"]],
                                       ["Risks", x["risks"]], ["Priority", x["priority"]]])
    d.add_heading("Limitations and assumptions", 1)
    for item in r["limitations"] or ["None recorded. Findings still depend on the accuracy of the source files."]:
        d.add_paragraph(item, style="List Bullet")
    if r["sources"]:
        d.add_heading("Sources", 1)
        table(["ID", "Source"], [[s["id"], s["source"]] for s in r["sources"]])
    out = io.BytesIO()
    d.save(out)
    return out.getvalue()
