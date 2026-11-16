import os
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

def main():
    # Locate the markdown report (created earlier)
    base_dir = Path(__file__).resolve().parents[2]  # backend directory
    md_path = base_dir / "project_work_report.md"
    pdf_path = base_dir / "audit_report.pdf"
    if not md_path.exists():
        raise FileNotFoundError(f"Markdown report not found at {md_path}")
    c = canvas.Canvas(str(pdf_path), pagesize=A4)
    width, height = A4
    y = height - 40
    with md_path.open(encoding="utf-8") as f:
        for raw_line in f:
            line = raw_line.rstrip()
            if not line:
                y -= 12
                continue
            # Simple handling: if line too long, split (very naive)
            max_chars = int((width - 80) / 7)  # approx 7 pts per char
            while len(line) > max_chars:
                part = line[:max_chars]
                c.drawString(40, y, part)
                line = line[max_chars:]
                y -= 12
                if y < 40:
                    c.showPage()
                    y = height - 40
            c.drawString(40, y, line)
            y -= 12
            if y < 40:
                c.showPage()
                y = height - 40
    c.save()
    print(f"Audit PDF generated at {pdf_path}")

if __name__ == "__main__":
    main()
