"""Generate a synthetic report for local rendering QA; never counted in evaluation."""

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.services.illustrations import illustration
from app.services.export_validation import validate_export
from app.services.pdf_generator import generate_pdf

if __name__ == "__main__":
    target = ROOT.parent / "artifacts" / "report-qa"
    target.mkdir(parents=True, exist_ok=True)
    result = illustration("serotonin")
    pdf = target / "synthetic-report.pdf"
    pdf.write_bytes(generate_pdf(validate_export(result.request, result)))
    print(f"Generated synthetic report: {pdf}")
    if importlib.util.find_spec("fitz"):
        import fitz

        document = fitz.open(pdf)
        for index, page in enumerate(document):
            page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5)).save(
                target / f"page-{index + 1}.png"
            )
        print(f"Rendered {len(document)} report pages")
    else:
        print(
            "PDF rendering requires PyMuPDF or Poppler; byte-level export checks have passed"
        )
