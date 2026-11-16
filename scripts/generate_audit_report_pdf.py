import os
from pathlib import Path

def escape_text(text: str) -> str:
    # Escape parentheses in PDF string literals
    return text.replace('(','\\(').replace(')','\\)')

def main():
    base_dir = Path(__file__).resolve().parents[2]  # backend directory
    md_path = base_dir / "project_work_report.md"
    pdf_path = base_dir / "audit_report.pdf"
    if not md_path.exists():
        raise FileNotFoundError(f"Markdown report not found at {md_path}")
    # Read markdown lines
    with md_path.open(encoding="utf-8") as f:
        lines = [line.rstrip() for line in f]
    # Build a very simple PDF (text only, Helvetica)
    # PDF objects will be constructed as strings then encoded to bytes.
    # Object 1: Catalog
    obj1 = "1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
    # Object 2: Pages
    obj2 = "2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
    # Object 3: Page with resources (Helvetica font)
    obj3 = "3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> >> >> /Contents 4 0 R >>\nendobj\n"
    # Build content stream: place each line vertically.
    content = []
    start_y = 750  # start near top
    for line in lines:
        if line == "":
            start_y -= 14
            continue
        # Escape parentheses
        esc = escape_text(line)
        # Simple text drawing at (40, start_y)
        content.append(f"BT /F1 12 Tf 40 {start_y} Td ({esc}) Tj ET")
        start_y -= 14
        if start_y < 40:
            break  # keep within one page for simplicity
    content_str = "\n".join(content)
    content_bytes = content_str.encode('utf-8')
    obj4 = f"4 0 obj\n<< /Length {len(content_bytes)} >>\nstream\n".encode('utf-8') + content_bytes + b"\nendstream\nendobj\n"
    # Assemble PDF
    pdf_parts = []
    pdf_parts.append(b"%PDF-1.4\n")
    pdf_parts.append(obj1.encode('utf-8'))
    pdf_parts.append(obj2.encode('utf-8'))
    pdf_parts.append(obj3.encode('utf-8'))
    pdf_parts.append(obj4)
    # xref table start offset
    xref_start = sum(len(p) for p in pdf_parts)
    # Build xref (5 entries: obj0 free + 4 objects)
    xref = b"xref\n0 5\n0000000000 65535 f \n"
    offset = 9  # after %PDF-1.4\n (9 bytes)
    for obj in [obj1, obj2, obj3, obj4]:
        xref += f"{offset:010} 00000 n \n".encode('utf-8')
        offset += len(obj)
    # Trailer
    trailer = b"trailer\n<< /Size 5 /Root 1 0 R >>\nstartxref\n" + str(xref_start).encode('utf-8') + b"\n%%EOF"
    pdf_parts.append(xref)
    pdf_parts.append(trailer)
    # Write PDF
    with pdf_path.open('wb') as f:
        for part in pdf_parts:
            f.write(part)
    print(f"Audit PDF generated at {pdf_path}")

if __name__ == '__main__':
    main()
