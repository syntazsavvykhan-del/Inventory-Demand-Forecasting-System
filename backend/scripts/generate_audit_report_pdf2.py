import os
from pathlib import Path

def escape_text(text: str) -> str:
    return text.replace('(','\\(').replace(')','\\)')

def main():
    # Path to the markdown report in the artifact directory
    artifact_dir = Path(r"C:/Users/Qutub Khan/.gemini/antigravity/brain/f1224d97-be11-4264-a1cd-a29b1df64bf7")
    md_path = artifact_dir / "project_work_report.md"
    pdf_path = artifact_dir / "audit_report.pdf"
    if not md_path.exists():
        raise FileNotFoundError(f"Markdown report not found at {md_path}")
    # Read markdown lines
    with md_path.open(encoding="utf-8") as f:
        lines = [line.rstrip('\n') for line in f]
    # Build very simple PDF (text only, Helvetica)
    obj1 = b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
    obj2 = b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
    obj3 = b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> >> >> /Contents 4 0 R >>\nendobj\n"
    # Build content stream
    start_y = 750
    content_parts = []
    for line in lines:
        if not line:
            start_y -= 14
            continue
        esc = escape_text(line)
        cmd = f"BT /F1 12 Tf 40 {start_y} Td ({esc}) Tj ET"
        content_parts.append(cmd)
        start_y -= 14
        if start_y < 40:
            break  # keep single page for simplicity
    content_str = "\n".join(content_parts)
    content_bytes = content_str.encode('utf-8')
    obj4 = b"4 0 obj\n<< /Length " + str(len(content_bytes)).encode('utf-8') + b" >>\nstream\n" + content_bytes + b"\nendstream\nendobj\n"
    # Assemble PDF
    pdf = [b"%PDF-1.4\n", obj1, obj2, obj3, obj4]
    xref_start = sum(len(p) for p in pdf)
    # xref table (5 entries: 0 free + 4 objects)
    xref = b"xref\n0 5\n0000000000 65535 f \n"
    offset = len(b"%PDF-1.4\n")
    for obj in [obj1, obj2, obj3, obj4]:
        xref += f"{offset:010} 00000 n \n".encode('utf-8')
        offset += len(obj)
    trailer = b"trailer\n<< /Size 5 /Root 1 0 R >>\nstartxref\n" + str(xref_start).encode('utf-8') + b"\n%%EOF"
    pdf.append(xref)
    pdf.append(trailer)
    # Write to file
    with pdf_path.open('wb') as f:
        for part in pdf:
            f.write(part)
    print(f"Audit PDF generated at {pdf_path}")

if __name__ == '__main__':
    main()
