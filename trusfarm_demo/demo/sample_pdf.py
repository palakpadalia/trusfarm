"""Tiny text-only PDFs marked "SAMPLE" for the document tracker.

Plain text in a box, no logos, seals, signatures or official layouts, so they can never be
mistaken for a real government or lab certificate. Written by hand (PDF 1.4) so nothing extra
needs installing.
"""


def _escape(text):
	return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def demo_pdf(document_type, ref, buyer):
	lines = [
		("Helvetica-Bold", 28, "SAMPLE DOCUMENT"),
		("Helvetica", 12, "Placeholder file. Not an official document."),
		("Helvetica", 12, ""),
		("Helvetica-Bold", 14, f"Placeholder for: {document_type}"),
		("Helvetica", 12, f"Order: {ref}"),
		("Helvetica", 12, f"Buyer: {buyer}"),
		("Helvetica", 12, ""),
		("Helvetica", 11, "This page stands in for the file a supplier, lab, agency or"),
		("Helvetica", 11, "authority would send. It has no official status, no seal and no signature."),
	]
	stream = ["0.6 0.6 0.6 RG 2 w 40 520 515 270 re S", "BT"]
	y = 750
	for font, size, text in lines:
		key = "/F2" if font.endswith("Bold") else "/F1"
		stream.append(f"{key} {size} Tf 1 0 0 1 60 {y} Tm ({_escape(text)}) Tj")
		y -= size + 12
	stream.append("ET")
	content = "\n".join(stream).encode("latin-1")
	objects = [
		b"<< /Type /Catalog /Pages 2 0 R >>",
		b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
		b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R /F2 5 0 R >> >> /Contents 6 0 R >>",
		b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
		b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>",
		b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream",
	]
	out = b"%PDF-1.4\n"
	offsets = []
	for i, body in enumerate(objects, 1):
		offsets.append(len(out))
		out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
	xref = len(out)
	out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
	out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
	out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
	return out
