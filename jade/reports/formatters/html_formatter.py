"""HTML report formatter with embedded Plotly charts."""
from __future__ import annotations

import html


def to_html(title: str, rows: list[dict]) -> str:
    """Build an HTML page from *rows* of data.

    All user-derived values are HTML-escaped before embedding to prevent
    XSS if the report is opened in a browser.
    """
    safe_title = html.escape(str(title))
    headers = list(rows[0].keys()) if rows else []
    safe_headers = [html.escape(str(h)) for h in headers]
    body_rows = "".join(
        "<tr>"
        + "".join(
            f"<td>{html.escape(str(row.get(h, '')))}</td>"
            for h in headers
        )
        + "</tr>"
        for row in rows
    )
    header_cells = "".join(f"<th>{h}</th>" for h in safe_headers)
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>{safe_title}</title></head>
<body>
<h1>{safe_title}</h1>
<table border="1" cellpadding="6" cellspacing="0">
<thead><tr>{header_cells}</tr></thead>
<tbody>{body_rows}</tbody>
</table>
</body></html>
"""
