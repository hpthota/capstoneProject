#!/usr/bin/env python3
"""
Convert BasicPyAgent/reports/Phase2_vs_Phase3_Report.md to PDF (fpdf2).

Run from repository root:
  PYTHONPATH=. python BasicPyAgent/scripts/phase2_vs_phase3_md_to_pdf.py

Reuses font discovery from generate_phase2_report.py (DejaVu / Arial Unicode / Helvetica fallback).
"""
from __future__ import annotations

import argparse
import importlib.util
import re
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))


def _load_phase2_helpers():
    path = _REPO_ROOT / "BasicPyAgent" / "scripts" / "generate_phase2_report.py"
    name = "basicpyagent_generate_phase2_report_font_helpers"
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError("Cannot load generate_phase2_report.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod._latin1_safe, mod._find_truetype_font_pair  # type: ignore[attr-defined]


def _strip_inline_md(s: str) -> str:
    s = re.sub(r"\*\*([^*]+)\*\*", r"\1", s)
    s = re.sub(r"`([^`]+)`", r"\1", s)
    s = re.sub(r"_([^_]+)_", r"\1", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    return s


def _render_markdown_to_pdf(
    md_text: str,
    out_path: Path,
    *,
    font_size: int = 9,
) -> None:
    try:
        from fpdf import FPDF
    except ImportError as e:
        raise SystemExit("fpdf2 is required: pip install -r requirements.txt") from e

    _latin1_safe, _find_truetype_font_pair = _load_phase2_helpers()
    ttf_pair = _find_truetype_font_pair()

    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=12)
    pdf.set_margins(14, 14, 14)
    pdf.add_page()

    if ttf_pair:
        reg, bold = ttf_pair
        pdf.add_font("BodyFont", "", str(reg))
        pdf.add_font("BodyFont", "B", str(bold))
        font_family = "BodyFont"
        tx = lambda s: s  # noqa: E731
    else:
        font_family = "helvetica"
        tx = _latin1_safe

    def emit_heading(text: str, level: int) -> None:
        pdf.ln(3 if level <= 2 else 1)
        size = 15 if level == 1 else 12 if level == 2 else 10
        pdf.set_font(font_family, "B", size)
        pdf.multi_cell(0, 6, tx(_strip_inline_md(text)))
        pdf.ln(1)

    def emit_body(text: str, *, size: int | None = None, style: str = "") -> None:
        pdf.set_font(font_family, style, size or font_size)
        pdf.multi_cell(0, 4.2, tx(_strip_inline_md(text)))
        pdf.ln(0.5)

    def emit_code_block(lines: list[str]) -> None:
        body = "\n".join(lines)
        pdf.set_font(font_family, "", font_size - 1)
        pdf.multi_cell(0, 3.8, tx(body))
        pdf.ln(1)
        pdf.set_font(font_family, "", font_size)

    lines = md_text.splitlines()
    i = 0
    in_code = False
    code_buf: list[str] = []

    while i < len(lines):
        raw = lines[i]
        line = raw.rstrip()
        i += 1

        if line.strip().startswith("```"):
            if in_code:
                emit_code_block(code_buf)
                code_buf = []
                in_code = False
            else:
                in_code = True
            continue

        if in_code:
            code_buf.append(raw)
            continue

        if not line.strip():
            pdf.ln(1)
            continue

        if line.startswith("# "):
            emit_heading(line[2:].strip(), 1)
            continue
        if line.startswith("## "):
            emit_heading(line[3:].strip(), 2)
            continue
        if line.startswith("### "):
            emit_heading(line[4:].strip(), 3)
            continue

        if line.strip().startswith("|") and re.search(r"\|", line[1:]):
            if re.match(r"^\|\s*-+", line.strip()):
                continue
            pdf.set_font(font_family, "", max(6, font_size - 2))
            pdf.multi_cell(0, 3.5, tx(_strip_inline_md(line)))
            pdf.ln(0.3)
            pdf.set_font(font_family, "", font_size)
            continue

        if line.lstrip().startswith("- "):
            emit_body("• " + line.lstrip()[2:].strip())
            continue

        emit_body(line.strip())

    out_path.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(out_path))


def main() -> int:
    parser = argparse.ArgumentParser(description="Convert Phase2_vs_Phase3_Report.md to PDF.")
    parser.add_argument(
        "--in",
        dest="in_path",
        type=Path,
        default=_REPO_ROOT / "BasicPyAgent" / "reports" / "Phase2_vs_Phase3_Report.md",
        help="Input Markdown path.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=_REPO_ROOT / "BasicPyAgent" / "reports" / "Phase2_vs_Phase3_Report.pdf",
        help="Output PDF path.",
    )
    parser.add_argument("--font-size", type=int, default=9, help="Body font size (default 9).")
    args = parser.parse_args()

    if not args.in_path.is_file():
        print(f"Missing input file: {args.in_path}", file=sys.stderr)
        return 1

    md = args.in_path.read_text(encoding="utf-8")
    _render_markdown_to_pdf(md, args.out, font_size=args.font_size)
    print(f"Wrote {args.out.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
