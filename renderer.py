"""Compile a complete problem statement with LaTeX, in TeXit's default style."""
from __future__ import annotations

import io
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


# 600 DPI produces a ~4,000 px-wide image at the default 17 cm layout.
# Set RENDER_DPI in .env to 900 for extra-large output if needed.
try:
    RENDER_DPI = int(os.getenv("RENDER_DPI", "900"))
except ValueError as exc:
    raise RuntimeError("RENDER_DPI must be an integer between 300 and 900.") from exc

if not 300 <= RENDER_DPI <= 900:
    raise RuntimeError("RENDER_DPI must be between 300 and 900.")

def _clean_source(message: str) -> str:
    message = message.strip()[:12000]

    # Remove Markdown code fences added around problem statements.
    fence = chr(96)
    message = re.sub(r"(?m)^\s*" + re.escape(fence) + r"{3,}[^\n]*\n?", "", message)
    message = re.sub(r"(?m)^\s*" + re.escape(fence) + r"{3,}\s*$", "", message)
    message = re.sub(re.escape(fence) + r"{3,}(?:tex|latex)?", "", message, flags=re.IGNORECASE)

    # ModsBot sometimes prefixes its problem text with a Discord user mention.
    # Drop only leading user mentions; do not render a literal "@user" label.
    message = re.sub(r"^(?:\s*<@!?\d+>\s*)+", "", message)

    # Replace any remaining Discord-only markup that LaTeX cannot interpret.
    message = re.sub(r"<@!?\d+>", r"\\texttt{@user}", message)
    message = re.sub(r"<@&\d+>", r"\\texttt{@role}", message)
    message = re.sub(r"<#\d+>", r"\\texttt{\#channel}", message)
    return message.strip()

def _document(source: str) -> str:
    # Native LaTeX fonts and layout, white glyphs on a solid black background.
    return r"""\documentclass[12pt]{article}
\usepackage[T1]{fontenc}
\usepackage{amsmath,amssymb,mathtools}
\usepackage{xcolor}
\usepackage[
  paperwidth=21cm,
  paperheight=100cm,
  margin=0.25cm
]{geometry}
\pagestyle{empty}
\setlength{\parindent}{0pt}
\linespread{1.15}
\setlength{\parskip}{0.65em}
\setlength{\jot}{6pt}
\setlength{\abovedisplayskip}{12pt plus 3pt minus 3pt}
\setlength{\belowdisplayskip}{12pt plus 3pt minus 3pt}
\color{white}
\begin{document}
\vspace*{2cm}
\noindent\hspace*{2cm}%
\begin{minipage}{\dimexpr\textwidth-4cm\relax}
""" + source + r"""
\end{minipage}
\par\vspace*{2cm}
\end{document}
"""

def render_to_bytes(message: str, image_width: int = 1400) -> io.BytesIO:
    """Return a high-resolution, tightly-cropped PNG with white text on black."""
    latex = shutil.which("latex")
    dvipng = shutil.which("dvipng")
    if not latex or not dvipng:
        missing = []
        if not latex:
            missing.append("latex")
        if not dvipng:
            missing.append("dvipng")
        raise RuntimeError(
            "TeXit-style rendering needs the system programs: "
            + ", ".join(missing)
            + ". Install texlive-latex-base and dvipng."
        )

    source = _clean_source(message) or r"\textit{(No text content found.)}"
    with tempfile.TemporaryDirectory(prefix="modsbot-tex-") as temp:
        workdir = Path(temp)
        tex_path = workdir / "problem.tex"
        tex_path.write_text(_document(source), encoding="utf-8")

        compile_result = subprocess.run(
            [
                latex,
                "-interaction=nonstopmode",
                "-halt-on-error",
                "-file-line-error",
                "problem.tex",
            ],
            cwd=workdir,
            capture_output=True,
            text=True,
            timeout=45,
        )
        dvi_path = workdir / "problem.dvi"
        if compile_result.returncode != 0 or not dvi_path.exists():
            log = compile_result.stdout + "\n" + compile_result.stderr
            useful = "\n".join(log.splitlines()[-35:])
            raise RuntimeError("LaTeX compilation failed:\n" + useful)

        png_path = workdir / "problem.png"
        render_result = subprocess.run(
            [
                dvipng,
                "-T", "tight",
                "-D", str(RENDER_DPI),
                "-bg", "Black",
                "-fg", "White",
                "-o", str(png_path),
                str(dvi_path),
            ],
            cwd=workdir,
            capture_output=True,
            text=True,
            timeout=45,
        )
        if render_result.returncode != 0 or not png_path.exists():
            log = render_result.stdout + "\n" + render_result.stderr
            raise RuntimeError("dvipng rendering failed:\n" + "\n".join(log.splitlines()[-25:]))

        output = io.BytesIO(png_path.read_bytes())
        output.seek(0)
        return output
