"""Markdown report formatter."""
from __future__ import annotations


def to_markdown(title: str, rows: list[dict]) -> str:
    if not rows:
        return f"# {title}\n\n_No data._\n"
    headers = list(rows[0].keys())
    lines = [f"# {title}\n", "| " + " | ".join(headers) + " |",
             "| " + " | ".join("---" for _ in headers) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(str(row.get(h, "")) for h in headers) + " |")
    return "\n".join(lines) + "\n"
