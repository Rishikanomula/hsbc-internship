"""
generate_sample_invoices.py
----------------------------
Creates a handful of sample invoice PDFs with different layouts so the
extractor (invoice_extractor.py) has real files to be tested against.

Run:
    python generate_sample_invoices.py
Output:
    sample_invoices/invoice_1.pdf ... invoice_4.pdf
"""

import os
from datetime import date
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

OUT_DIR = os.path.join(os.path.dirname(__file__), "sample_invoices")
os.makedirs(OUT_DIR, exist_ok=True)

styles = getSampleStyleSheet()
title_style = ParagraphStyle("TitleStyle", parent=styles["Title"], fontSize=20)
normal = styles["Normal"]
bold = ParagraphStyle("bold", parent=normal, fontName="Helvetica-Bold")


def build_invoice(filename, invoice_no, inv_date, vendor, customer,
                   items, label_style="standard"):
    """
    items: list of (description, qty, unit_price) tuples
    label_style: "standard" or "alt" -> varies header wording so the
                 extractor has to cope with different layouts/labels.
    """
    path = os.path.join(OUT_DIR, filename)
    doc = SimpleDocTemplate(path, pagesize=letter,
                             topMargin=0.7 * inch, bottomMargin=0.7 * inch)
    story = []

    story.append(Paragraph(vendor, title_style))
    story.append(Spacer(1, 6))
    story.append(Paragraph("INVOICE", bold))
    story.append(Spacer(1, 12))

    if label_style == "standard":
        meta = [
            ["Invoice Number:", invoice_no],
            ["Invoice Date:", inv_date],
            ["Billed To:", customer],
        ]
    else:
        meta = [
            ["Inv #:", invoice_no],
            ["Date:", inv_date],
            ["Customer Name:", customer],
        ]

    meta_table = Table(meta, colWidths=[1.6 * inch, 4 * inch])
    meta_table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 18))

    header = ["Description", "Qty", "Unit Price", "Total"]
    rows = [header]
    grand_total = 0.0
    for desc, qty, price in items:
        line_total = qty * price
        grand_total += line_total
        rows.append([desc, str(qty), f"Rs {price:,.2f}", f"Rs {line_total:,.2f}"])

    rows.append(["", "", "Total Amount:", f"Rs {grand_total:,.2f}"])

    item_table = Table(rows, colWidths=[2.6 * inch, 0.8 * inch, 1.3 * inch, 1.3 * inch])
    item_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f2d50")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (-2, -1), (-1, -1), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -2), 0.5, colors.grey),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("LINEABOVE", (-2, -1), (-1, -1), 1, colors.black),
    ]))
    story.append(item_table)
    story.append(Spacer(1, 24))
    story.append(Paragraph("Thank you for your business.", normal))

    doc.build(story)
    print(f"Created {path}")


def main():
    build_invoice(
        "invoice_1.pdf",
        invoice_no="INV-2024-001",
        inv_date="12 Jan 2024",
        vendor="Acme Corp",
        customer="Estelle Darcy",
        items=[
            ("2 kg Tomato", 1, 50.00),
            ("Green Pea", 1, 50.00),
            ("5kg Atta", 1, 100.00),
            ("Beverages", 1, 150.00),
            ("Snacks", 1, 1500.00),
            ("Chicken 1kg", 1, 600.00),
        ],
        label_style="standard",
    )

    build_invoice(
        "invoice_2.pdf",
        invoice_no="INV-2024-002",
        inv_date="18 Jan 2024",
        vendor="TechSupplies",
        customer="Gabriel Camelchowder",
        items=[
            ("Preliminary Design Services", 1, 5000.00),
            ("Schematic Design Services", 1, 7500.00),
            ("Design Development Services", 1, 10000.00),
            ("Construction Documents Services", 1, 15000.00),
            ("Bidding and Negotiation Services", 1, 5000.00),
            ("Construction Administration Services", 1, 10000.00),
        ],
        label_style="alt",
    )

    build_invoice(
        "invoice_3.pdf",
        invoice_no="INV-2024-003",
        inv_date="03 Feb 2024",
        vendor="Nimbus Logistics Pvt Ltd",
        customer="Riya Sharma",
        items=[
            ("Warehouse Storage Fee", 2, 2000.00),
            ("Freight Charges", 1, 4500.00),
            ("Packaging Materials", 5, 120.00),
        ],
        label_style="standard",
    )

    build_invoice(
        "invoice_4.pdf",
        invoice_no="INV-2024-004",
        inv_date="27 Feb 2024",
        vendor="BrightWave Consulting",
        customer="Daniel Cho",
        items=[
            ("Strategy Workshop", 1, 12000.00),
            ("Market Research Report", 1, 8500.00),
        ],
        label_style="alt",
    )

    print(f"\nAll sample invoices written to: {OUT_DIR}")


if __name__ == "__main__":
    main()
