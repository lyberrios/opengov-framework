import re
import sqlite3
from collections import defaultdict
from datetime import UTC
from decimal import Decimal
from html import escape
from pathlib import Path

import streamlit as st
from pydantic import ValidationError

from opengov.storage.sqlite_storage import SQLiteStorage

st.set_page_config(page_title="OpenGov Framework", page_icon="🏛️", layout="wide")
ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / "data" / "opengov.db"
# Load and inject the dashboard stylesheet.
css = Path(__file__).with_name("styles.css").read_text(encoding="utf-8")

st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def safe(value):
    """Escape database values before rendering HTML."""
    return escape(str(value if value is not None else "—"))


def quality(value):
    if value is None:
        return "—"
    css = "low-quality" if value < 0.95 else ""
    return f'<span class="{css}">{value:.2%}</span>'


def format_timestamp(value):
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)

    value = value.astimezone(UTC)

    date = value.strftime("%d %b %Y")

    return f'<span class="audit-date">{safe(date)}</span>'


def format_validation_error(error, error_type):
    """Extract readable validation details from stored errors."""

    message = str(error)

    # Extract the original Pydantic validation rule.
    match = re.search(r"\[type=([^,\]]+)", message)

    rule = match.group(1) if match else error_type

    # Identify the affected field and validation message.
    lines = [line.strip() for line in message.splitlines() if line.strip()]

    field = None
    description = message.split("[type=", 1)[0].strip()

    if match and len(lines) >= 3:
        field = lines[1]
        description = lines[2].split("[type=", 1)[0].strip()

    # Provide concise descriptions for common validation rules.
    descriptions = {
        "decimal_parsing": "Invalid decimal value",
        "greater_than_equal": description,
        "missing": "Required field is missing",
        "int_parsing": "Invalid integer value",
        "string_pattern_mismatch": "Invalid field format",
        "less_than_equal": description,
        "string_too_short": "Value is too short",
    }

    description = descriptions.get(rule, description)

    return rule, field, description


def panel(title, headers, rows, note=""):
    """Render a compact, accessible institutional data table."""
    heading = "".join(f'<th scope="col">{safe(h)}</th>' for h in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>" for row in rows
    )
    if not rows:
        body = f'<tr><td colspan="{len(headers)}">No matching records.</td></tr>'
    st.markdown(
        f'<div class="og-panel"><div class="og-heading"><h2>{safe(title)}</h2><small>{safe(note)}</small></div><div class="og-scroll"><table><thead><tr>{heading}</tr></thead><tbody>{body}</tbody></table></div></div>',
        unsafe_allow_html=True,
    )


st.markdown(
    '<div class="og-header"><h1>OpenGov Framework</h1><p>Public data interoperability and quality monitoring</p><small>Demonstration environment · v0.1.0</small></div>',
    unsafe_allow_html=True,
)
if not DATABASE.is_file():
    st.error(
        "Database not found. Run python demo_pipeline.py from the project root first."
    )
    st.stop()

# Read persisted records using the existing storage interface.
try:
    storage = SQLiteStorage(DATABASE)
    records = storage.get_records()
    rejections = storage.get_rejected_records()
except (sqlite3.Error, ValidationError) as exc:
    st.error(f"Unable to read the database: {exc}")
    st.stop()

# Global indicators describe the stored database, not a single ETL run.
scores = [r.quality_score for r in records if r.quality_score is not None]
mean = sum(scores) / len(scores) if scores else None
st.markdown(
    f"""<div class="og-kpis">
<div><small>Accepted records</small><strong>{len(records):,}</strong><small>Validated records stored</small></div>
<div><small>Rejection events</small><strong class="rejected">{len(rejections):,}</strong><small>Historical audit events</small></div>
<div><small>Average quality score</small><strong>{quality(mean)}</strong><small>Mean across scored records</small></div>
</div>""",
    unsafe_allow_html=True,
)
st.caption(
    "Database-wide indicators. Filters below apply to the record explorer and budget chart; the audit log is filtered by source only."
)

# Populate filters from actual stored data.
a, b, c = st.columns([1, 1, 2])
domain = a.selectbox(
    "Domain",
    [None, *sorted({r.domain for r in records})],
    format_func=lambda x: x or "All domains",
)
sources = sorted(
    {r.source.source_id for r in records} | {r.source_id for r in rejections}
)
source = b.selectbox(
    "Source", [None, *sources], format_func=lambda x: x or "All sources"
)
query = (
    c.text_input("Search records", placeholder="ID, title or category")
    .strip()
    .casefold()
)
filtered = [
    r
    for r in records
    if (domain is None or r.domain == domain)
    and (source is None or r.source.source_id == source)
    and (
        not query
        or query
        in f"{r.id} {r.external_id} {r.title} {r.payload.get('category', '')}".casefold()
    )
]

# Never aggregate monetary values across different currencies.
totals = defaultdict(lambda: defaultdict(Decimal))
for r in filtered:
    if r.domain == "budget":
        totals[r.payload["currency"]][r.payload["category"]] += Decimal(
            str(r.payload["amount_allocated"])
        )
for currency, categories in sorted(totals.items()):
    maximum = max(categories.values(), default=Decimal(0))
    bars = []
    for category, amount in sorted(
        categories.items(), key=lambda item: item[1], reverse=True
    ):
        width = float(amount / maximum * 100) if maximum else 0
        bars.append(
            f'<div class="og-bar"><span>{safe(category)}</span><div class="og-track"><div style="width:{width:.4f}%"></div></div><span class="og-number">{amount:,.2f}</span></div>'
        )
    st.markdown(
        f'<div class="og-panel"><div class="og-heading"><h2>Budget allocation by category</h2><small>{safe(currency)}</small></div>{"".join(bars)}</div>',
        unsafe_allow_html=True,
    )

rows = []
for r in filtered:
    amount = r.payload.get("amount_allocated")
    money = (
        f"{Decimal(str(amount)):,.2f} {safe(r.payload.get('currency'))}"
        if amount is not None
        else "—"
    )
    rows.append(
        [
            f"<code>{safe(r.external_id or r.id)}</code>",
            safe(r.title),
            safe(r.domain),
            safe(r.source.source_id),
            money,
            quality(r.quality_score),
        ]
    )
panel(
    "Public records",
    ["ID", "Title", "Domain", "Source", "Allocated", "Quality"],
    rows,
    f"{len(rows)} records",
)

# Filter historical rejection events by source.
audit = [r for r in rejections if source is None or r.source_id == source]

# Display the most recent rejection events first.
audit = sorted(
    audit,
    key=lambda r: r.rejected_at,
    reverse=True,
)

audit_rows = []

for r in audit:
    rule, field, description = format_validation_error(
        r.error,
        r.error_type,
    )

    detail = f'<span class="audit-description">{safe(description)}</span>'

    if field:
        detail += f'<code class="audit-field">{safe(field)}</code>'

    audit_rows.append(
        [
            format_timestamp(r.rejected_at),
            safe(r.row_number),
            f'<code class="audit-source">{safe(r.source_id)}</code>',
            f'<code class="rejected audit-rule">{safe(rule)}</code>',
            detail,
        ]
    )

panel(
    "Rejection audit log",
    ["Timestamp (UTC)", "Row", "Source", "Validation rule", "Detail"],
    audit_rows,
    f"{len(audit_rows)} events",
)

# Preserve access to complete technical error messages.
if audit:
    with st.expander("Technical details"):
        selected = st.selectbox(
            "Select rejection event",
            options=range(len(audit)),
            format_func=lambda i: (
                f"{audit[i].rejected_at.isoformat()} | "
                f"{audit[i].source_id} | "
                f"Row {audit[i].row_number}"
            ),
        )

        event = audit[selected]

        st.caption(f"Original error type: {event.error_type}")
        st.code(event.error, language="text")

st.caption(
    "Audit events are historical and may repeat across "
    "pipeline executions. Quality scores measure configured "
    "rules, not factual accuracy."
)

st.markdown(
    '<div class="og-footer">Demonstration dataset · OpenGov Framework v0.1.0</div>',
    unsafe_allow_html=True,
)
