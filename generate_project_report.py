from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parent
HTML_PATH = ROOT / "reports" / "project_report.html"
PDF_PATH = ROOT / "reports" / "Zippto_Night_Owl_Project_Report.pdf"


def find_browser() -> str | None:
    candidates = [
        shutil.which("google-chrome"),
        shutil.which("chrome"),
        shutil.which("msedge"),
        shutil.which("microsoft-edge"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return str(candidate)
    return None


def main() -> None:
    if not HTML_PATH.exists():
        raise FileNotFoundError(f"Report HTML not found: {HTML_PATH}")

    browser = find_browser()
    if not browser:
        raise RuntimeError(
            "No Chrome or Edge browser was found. Open reports/project_report.html "
            "and use Print -> Save as PDF."
        )

    command = [
        browser,
        "--headless",
        "--disable-gpu",
        "--no-pdf-header-footer",
        f"--print-to-pdf={PDF_PATH}",
        HTML_PATH.as_uri(),
    ]
    subprocess.run(command, check=True)
    if not PDF_PATH.exists() or PDF_PATH.stat().st_size == 0:
        raise RuntimeError("PDF generation finished without creating a valid file")
    print(f"Created PDF: {PDF_PATH}")


if __name__ == "__main__":
    main()
