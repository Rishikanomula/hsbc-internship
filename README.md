# AI-Based Invoice Data Extraction (CLI)

A Python command-line tool that reads PDF invoices, extracts key fields and
line items using pattern matching + optional spaCy NLP, cleans the data with
pandas, and exports everything to structured CSV files.

This implements the system described in the *"Internship in Data Handling
Using Artificial Intelligence Tools at HSBC"* report — built here as a
command-line tool instead of the original Tkinter GUI.

## What it does (maps to the report's methodology)

| Report Step              | This Project                                          |
|---------------------------|--------------------------------------------------------|
| 1. Data Collection        | `generate_sample_invoices.py` creates test invoices    |
| 2. PDF Processing         | `pdfplumber` reads text + tables from each PDF          |
| 3. Data Extraction        | Regex/pattern matching + optional spaCy NER             |
| 4. Data Cleaning/Validation | Whitespace/currency normalization, missing-field checks |
| 5. CSV Generation         | `pandas` DataFrame → CSV (summary + line items)        |
| 6. GUI Development        | Replaced with a simple CLI (`argparse`) per your request |
| 7. Testing & Optimization | Run against 4 differently-laid-out sample invoices      |

## Setup

```bash
pip install pdfplumber pandas reportlab
```

spaCy is optional but recommended (the report calls for NLP-based entity
extraction to back up the regex). Without it, the tool still works fine —
it just relies on regex alone for vendor/customer names.

```bash
pip install spacy
python -m spacy download en_core_web_sm
```

The script auto-detects whether spaCy + the model are installed and tells
you in the console output (`spaCy NLP active: Yes/No`).

## Usage

### 1. Generate sample invoices (optional, for testing)

```bash
python generate_sample_invoices.py
```

Creates 4 invoices with different layouts/label wording in
`sample_invoices/`.

### 2. Run the extractor

Process a whole folder of invoices:

```bash
python invoice_extractor.py --input sample_invoices --output output/invoices_summary.csv --line-items output/line_items.csv
```

Process a single invoice:

```bash
python invoice_extractor.py --input sample_invoices/invoice_1.pdf
```

Options:
- `--input / -i` — a PDF file or a folder of PDFs (required)
- `--output / -o` — summary CSV path (default `output/invoices_summary.csv`)
- `--line-items / -l` — line-items CSV path (default `output/line_items.csv`, pass `""` to skip)
- `--quiet / -q` — suppress per-file console logging

### Output

**Summary CSV** — one row per invoice:
`File, Vendor, Invoice Number, Invoice Date, Customer Name, Total Amount, Line Items Found, Warnings`

**Line items CSV** — one row per product/service line:
`Invoice Number, Vendor, Description, Qty, Unit Price, Line Total`

The console also prints a results summary (invoices processed, fields
extracted, accuracy %) similar to the report's "Results and Download" page.

## Using your own invoices

Drop any PDF invoices into a folder and point `--input` at it. The regex
patterns in `invoice_extractor.py` (`PATTERNS` dict) cover common label
variants ("Invoice Number" / "Inv #", "Billed To" / "Customer Name", etc.).
If your invoices use very different wording, add more alternatives to
`PATTERNS` — that's the easiest extension point.

## Known limitations (also noted in the original report's Future Scope)

- No OCR — scanned/image-only PDFs won't yield text (a warning is logged).
- Table extraction relies on pdfplumber detecting a real table grid; invoices
  with item lists as plain paragraphs (no table lines) will get 0 line items.
- Regex-based field extraction works best on consistent labels; wildly
  different invoice templates may need pattern tuning.
