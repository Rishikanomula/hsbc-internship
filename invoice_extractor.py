"""
invoice_extractor.py
---------------------
AI-based invoice data extraction tool.

Pipeline (mirrors the project's methodology):
  1. PDF Processing   -> pdfplumber reads text & tables from each invoice
  2. Data Extraction   -> regex/pattern matching pulls invoice no., date,
                          vendor, totals; spaCy NLP (if installed) helps
                          confirm vendor/customer names via NER
  3. Cleaning/Validate -> strip whitespace, normalize currency/numbers,
                          flag missing fields
  4. CSV Generation    -> pandas DataFrame written out as structured CSV
  5. Reporting         -> console summary (invoices processed, fields
                          extracted, basic confidence score)

Usage:
    python invoice_extractor.py --input sample_invoices --output output/invoices.csv
    python invoice_extractor.py --input sample_invoices/invoice_1.pdf
    python invoice_extractor.py --input sample_invoices --line-items output/line_items.csv

Run with --help for all options.
"""

import argparse
import os
import re
import sys
import glob
from datetime import datetime

import pandas as pd
import pdfplumber

# ---------------------------------------------------------------------------
# Optional spaCy NLP layer.
# The report calls for spaCy-based NLP to help confirm entities like vendor
# / customer names. spaCy + its English model are a sizeable download, so
# this script works perfectly well without them (pure regex/pattern
# matching) but will automatically use spaCy's Named Entity Recognition to
# double check / fill in vendor and customer names whenever it's available.
#
# To enable it:
#   pip install spacy
#   python -m spacy download en_core_web_sm
# ---------------------------------------------------------------------------
_NLP = None
_SPACY_AVAILABLE = False
try:
    import spacy
    try:
        _NLP = spacy.load("en_core_web_sm")
        _SPACY_AVAILABLE = True
    except OSError:
        # spaCy is installed but the language model hasn't been downloaded.
        _NLP = None
        _SPACY_AVAILABLE = False
except ImportError:
    _NLP = None
    _SPACY_AVAILABLE = False


# ---------------------------------------------------------------------------
# Step 2: Regex patterns for field extraction
# Multiple alternative labels are included for each field so the system can
# cope with different invoice layouts/wordings, per the report's goals.
# ---------------------------------------------------------------------------
PATTERNS = {
    "invoice_number": [
        r"(?:invoice\s*(?:number|no\.?|#)|inv\s*#)\s*:?\s*([A-Za-z0-9\-\/]+)",
    ],
    "invoice_date": [
        r"(?:invoice\s*date|date)\s*:?\s*([0-9]{1,2}\s*[A-Za-z]{3,9}\s*[0-9]{2,4}"
        r"|[0-9]{1,2}[\/\-][0-9]{1,2}[\/\-][0-9]{2,4})",
    ],
    "customer_name": [
        r"(?:billed\s*to|customer\s*name|bill\s*to|customer)\s*:?\s*([A-Za-z .,&]+)",
    ],
    "total_amount": [
        r"total\s*amount\s*:?\s*(?:rs\.?|inr|\$|₹)?\s*([0-9,]+\.?[0-9]*)",
        r"\btotal\b\s*:?\s*(?:rs\.?|inr|\$|₹)?\s*([0-9,]+\.?[0-9]*)",
    ],
}


def _first_match(patterns, text, flags=re.IGNORECASE):
    """Return the first regex match (group 1) from a list of patterns."""
    for pat in patterns:
        m = re.search(pat, text, flags)
        if m:
            return m.group(1).strip()
    return None


def clean_money(value):
    """Strip currency symbols/commas and convert to float; None if invalid."""
    if value is None:
        return None
    cleaned = re.sub(r"[^\d.]", "", value)
    try:
        return float(cleaned) if cleaned else None
    except ValueError:
        return None


def clean_text_field(value):
    if value is None:
        return None
    return re.sub(r"\s+", " ", value).strip().strip(",")


# ---------------------------------------------------------------------------
# Step 1 + 2: Read one PDF and extract header fields + line items
# ---------------------------------------------------------------------------
def extract_invoice(pdf_path):
    """
    Returns a dict:
        {
            "file": ...,
            "vendor": ...,
            "invoice_number": ...,
            "invoice_date": ...,
            "customer_name": ...,
            "total_amount": ...,
            "line_items": [ {description, qty, unit_price, total}, ... ],
            "warnings": [ ... ],
        }
    Raises on unreadable/corrupted files; caller handles that.
    """
    warnings = []
    full_text = ""
    tables = []

    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text() or ""
            full_text += page_text + "\n"
            page_tables = page.extract_tables()
            if page_tables:
                tables.extend(page_tables)

    if not full_text.strip():
        warnings.append("No extractable text found (may be a scanned/image-based PDF; OCR not applied).")

    # Vendor name: heuristically the first non-empty line of the document
    # (matches how the sample invoices are laid out: company name first).
    first_line = next((l.strip() for l in full_text.splitlines() if l.strip()), None)
    vendor = clean_text_field(first_line)

    invoice_number = clean_text_field(_first_match(PATTERNS["invoice_number"], full_text))
    invoice_date = clean_text_field(_first_match(PATTERNS["invoice_date"], full_text))
    customer_name = clean_text_field(_first_match(PATTERNS["customer_name"], full_text))
    total_amount = clean_money(_first_match(PATTERNS["total_amount"], full_text))

    if not invoice_number:
        warnings.append("Invoice number not found.")
    if not invoice_date:
        warnings.append("Invoice date not found.")
    if total_amount is None:
        warnings.append("Total amount not found.")

    # --- spaCy NLP cross-check (only runs if spaCy + model are available) ---
    if _SPACY_AVAILABLE:
        try:
            doc = _NLP(full_text[:5000])  # cap length for speed
            org_entities = [ent.text.strip() for ent in doc.ents if ent.label_ == "ORG"]
            person_entities = [ent.text.strip() for ent in doc.ents if ent.label_ == "PERSON"]

            if not vendor and org_entities:
                vendor = org_entities[0]
            if not customer_name and person_entities:
                customer_name = person_entities[0]
        except Exception as e:
            warnings.append(f"spaCy NLP step skipped due to error: {e}")
    else:
        warnings.append("spaCy/NER not available - using regex/pattern matching only.")

    # --- Line items from the extracted table (Step 2 cont.) ---
    line_items = []
    if tables:
        header_row, *data_rows = tables[0]
        header_lower = [str(h).strip().lower() if h else "" for h in header_row]

        def col_index(*names):
            for n in names:
                if n in header_lower:
                    return header_lower.index(n)
            return None

        desc_idx = col_index("description", "items", "item")
        qty_idx = col_index("qty", "quantity")
        price_idx = col_index("unit price", "price")
        total_idx = col_index("total")

        for row in data_rows:
            if not row or all(c in (None, "") for c in row):
                continue
            # Skip the grand-total summary row (no qty/price present)
            description = row[desc_idx] if desc_idx is not None and desc_idx < len(row) else None
            qty = row[qty_idx] if qty_idx is not None and qty_idx < len(row) else None
            unit_price = row[price_idx] if price_idx is not None and price_idx < len(row) else None
            line_total = row[total_idx] if total_idx is not None and total_idx < len(row) else None

            if description and (qty or unit_price):
                line_items.append({
                    "description": clean_text_field(description),
                    "qty": qty.strip() if qty else None,
                    "unit_price": clean_money(unit_price),
                    "line_total": clean_money(line_total),
                })
    else:
        warnings.append("No table detected for line items.")

    return {
        "file": os.path.basename(pdf_path),
        "vendor": vendor,
        "invoice_number": invoice_number,
        "invoice_date": invoice_date,
        "customer_name": customer_name,
        "total_amount": total_amount,
        "line_items": line_items,
        "warnings": warnings,
    }


# ---------------------------------------------------------------------------
# Step 6/7: Driver - process a file or a folder, build DataFrames, export CSV
# ---------------------------------------------------------------------------
def gather_pdf_paths(input_path):
    if os.path.isdir(input_path):
        return sorted(glob.glob(os.path.join(input_path, "*.pdf")))
    if os.path.isfile(input_path) and input_path.lower().endswith(".pdf"):
        return [input_path]
    return []


def run(input_path, summary_csv, line_items_csv, verbose=True):
    pdf_paths = gather_pdf_paths(input_path)
    if not pdf_paths:
        print(f"No PDF files found at: {input_path}")
        sys.exit(1)

    summary_rows = []
    line_item_rows = []
    total_fields_expected = 0
    total_fields_found = 0
    processed_ok = 0
    failed = []

    for path in pdf_paths:
        try:
            result = extract_invoice(path)
        except Exception as e:
            failed.append((os.path.basename(path), str(e)))
            if verbose:
                print(f"[ERROR] Could not process {path}: {e}")
            continue

        processed_ok += 1

        core_fields = ["vendor", "invoice_number", "invoice_date", "customer_name", "total_amount"]
        total_fields_expected += len(core_fields)
        total_fields_found += sum(1 for f in core_fields if result.get(f) not in (None, ""))

        summary_rows.append({
            "File": result["file"],
            "Vendor": result["vendor"],
            "Invoice Number": result["invoice_number"],
            "Invoice Date": result["invoice_date"],
            "Customer Name": result["customer_name"],
            "Total Amount": result["total_amount"],
            "Line Items Found": len(result["line_items"]),
            "Warnings": "; ".join(result["warnings"]) if result["warnings"] else "",
        })

        for item in result["line_items"]:
            line_item_rows.append({
                "Invoice Number": result["invoice_number"],
                "Vendor": result["vendor"],
                "Description": item["description"],
                "Qty": item["qty"],
                "Unit Price": item["unit_price"],
                "Line Total": item["line_total"],
            })

        if verbose:
            status = "OK" if not result["warnings"] else "OK (with warnings)"
            print(f"[{status}] {result['file']} -> "
                  f"{result['invoice_number'] or 'N/A'} | "
                  f"{result['vendor'] or 'N/A'} | "
                  f"Rs {result['total_amount'] if result['total_amount'] is not None else 'N/A'} | "
                  f"{len(result['line_items'])} line item(s)")
            for w in result["warnings"]:
                print(f"          - note: {w}")

    # --- Build DataFrames & export ---
    summary_df = pd.DataFrame(summary_rows)
    os.makedirs(os.path.dirname(summary_csv) or ".", exist_ok=True)
    summary_df.to_csv(summary_csv, index=False)

    if line_items_csv:
        line_items_df = pd.DataFrame(line_item_rows)
        os.makedirs(os.path.dirname(line_items_csv) or ".", exist_ok=True)
        line_items_df.to_csv(line_items_csv, index=False)

    # --- Console "results page" summary, mirroring report Fig 4.5 ---
    accuracy = (total_fields_found / total_fields_expected * 100) if total_fields_expected else 0
    print("\n" + "=" * 50)
    print("EXTRACTION COMPLETE")
    print("=" * 50)
    print(f"Invoices found:          {len(pdf_paths)}")
    print(f"Invoices processed OK:   {processed_ok}")
    print(f"Invoices failed:         {len(failed)}")
    print(f"Fields extracted:        {total_fields_found}/{total_fields_expected}")
    print(f"Field-level accuracy:    {accuracy:.1f}%")
    print(f"Line items extracted:    {len(line_item_rows)}")
    print(f"spaCy NLP active:        {'Yes' if _SPACY_AVAILABLE else 'No (regex-only fallback)'}")
    print(f"Summary CSV written to: {summary_csv}")
    if line_items_csv:
        print(f"Line items CSV written to: {line_items_csv}")
    if failed:
        print("\nFailed files:")
        for fname, err in failed:
            print(f"  - {fname}: {err}")
    print("=" * 50)

    return summary_df


def main():
    parser = argparse.ArgumentParser(
        description="Extract structured data from PDF invoices into CSV (AI-assisted)."
    )
    parser.add_argument("--input", "-i", required=True,
                         help="Path to a single invoice PDF or a folder of PDFs.")
    parser.add_argument("--output", "-o", default="output/invoices_summary.csv",
                         help="Path to write the summary CSV (one row per invoice).")
    parser.add_argument("--line-items", "-l", default="output/line_items.csv",
                         help="Path to write the line-items CSV (one row per item). "
                              "Pass an empty string to skip.")
    parser.add_argument("--quiet", "-q", action="store_true",
                         help="Suppress per-file console output.")
    args = parser.parse_args()

    run(args.input, args.output,
        args.line_items if args.line_items else None,
        verbose=not args.quiet)


if __name__ == "__main__":
    main()
