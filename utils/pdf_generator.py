"""
AI Personal Finance Manager - Hardened PDF Report Generator
"""

from typing import Dict, Any
from fpdf import FPDF


def _ascii_safe(text: Any) -> str:
    """Ensure strings are Latin-1 safe for built-in Helvetica PDF fonts."""
    if text is None:
        return ""
    s = str(text)
    replacements = {
        "₹": "Rs. ",
        "—": "-",
        "–": "-",
        "’": "'",
        "‘": "'",
        "“": '"',
        "”": '"',
        "•": "*",
    }
    for src, dst in replacements.items():
        s = s.replace(src, dst)
    return s.encode("latin-1", errors="ignore").decode("latin-1")


class PDFReportGenerator(FPDF):
    def __init__(self):
        super().__init__()
        self.set_auto_page_break(auto=True, margin=15)

    def header(self):
        self.set_font('Helvetica', 'B', 18)
        self.set_text_color(16, 185, 129)
        self.cell(0, 10, 'AI Personal Finance Manager', border=0, new_x="LMARGIN", new_y="NEXT", align='C')
        self.set_font('Helvetica', 'I', 11)
        self.set_text_color(100, 116, 139)
        self.cell(0, 8, 'Executive Financial Intelligence Report', border=0, new_x="LMARGIN", new_y="NEXT", align='C')
        self.ln(6)

    def footer(self):
        self.set_y(-15)
        self.set_font('Helvetica', 'I', 8)
        self.set_text_color(128, 128, 128)
        self.cell(0, 10, f'Confidential Financial Statement | Page {self.page_no()}', align='C')

    def generate_pdf(self, report: Dict[str, Any], currency_label: str = "INR") -> bytes:
        self.add_page()
        prefix = "Rs. " if currency_label.upper() == "INR" else f"{currency_label.upper()} "

        period = report.get('period', {})
        self.set_font('Helvetica', 'B', 13)
        self.set_text_color(15, 23, 42)
        self.cell(0, 9, _ascii_safe(f"Reporting Period: {period.get('start', '')} to {period.get('end', '')}"), new_x="LMARGIN", new_y="NEXT")
        self.ln(4)

        # Summary
        self.set_font('Helvetica', 'B', 12)
        self.set_fill_color(241, 245, 249)
        self.cell(0, 9, ' Financial Summary', new_x="LMARGIN", new_y="NEXT", fill=True)
        self.ln(2)

        summary = report.get('summary', {})
        self.set_font('Helvetica', '', 11)
        rows = [
            ('Total Income', f"{prefix}{summary.get('total_income', 0):,.2f}"),
            ('Total Spending', f"{prefix}{summary.get('total_spending', 0):,.2f}"),
            ('Net Cash Flow', f"{prefix}{summary.get('net_flow', 0):,.2f}"),
            ('Savings Rate', f"{summary.get('savings_rate', 0):.1f}%"),
            ('Transactions Analyzed', f"{summary.get('transaction_count', 0)}"),
        ]
        for label, val in rows:
            self.cell(65, 8, _ascii_safe(label + ':'), border=0)
            self.cell(0, 8, _ascii_safe(val), border=0, new_x="LMARGIN", new_y="NEXT")
        self.ln(6)

        # Health Score if available
        health = report.get('health_score')
        if health:
            self.set_font('Helvetica', 'B', 12)
            self.cell(0, 9, ' Financial Health Score', new_x="LMARGIN", new_y="NEXT", fill=True)
            self.ln(2)
            self.set_font('Helvetica', '', 11)
            self.cell(65, 8, 'Overall Score:', border=0)
            self.cell(0, 8, _ascii_safe(f"{health.get('overall_score', 0):.0f}/100 (Grade {health.get('grade', 'N/A')})"), border=0, new_x="LMARGIN", new_y="NEXT")
            for k, v in health.get('component_scores', {}).items():
                self.cell(65, 7, _ascii_safe(k.replace('_', ' ').title() + ':'), border=0)
                self.cell(0, 7, _ascii_safe(f"{v:.1f}/100"), border=0, new_x="LMARGIN", new_y="NEXT")
            self.ln(6)

        # Category Breakdown
        categories = report.get('category_breakdown', [])
        if categories:
            self.set_font('Helvetica', 'B', 12)
            self.cell(0, 9, ' Top Expense Categories', new_x="LMARGIN", new_y="NEXT", fill=True)
            self.ln(2)
            self.set_font('Helvetica', '', 11)
            for cat in categories[:10]:
                self.cell(75, 8, _ascii_safe(f"{cat.get('category', 'Other')}:"), border=0)
                self.cell(0, 8, _ascii_safe(f"{prefix}{cat.get('total_amount', 0):,.2f} ({cat.get('percentage', 0):.1f}%)"), border=0, new_x="LMARGIN", new_y="NEXT")
            self.ln(6)

        # Top Merchants
        merchants = report.get('merchant_summary', [])
        if merchants:
            self.set_font('Helvetica', 'B', 12)
            self.cell(0, 9, ' Top Merchants', new_x="LMARGIN", new_y="NEXT", fill=True)
            self.ln(2)
            self.set_font('Helvetica', '', 11)
            for m in merchants[:10]:
                self.cell(75, 8, _ascii_safe(str(m.get('merchant', ''))[:28]), border=0)
                self.cell(0, 8, _ascii_safe(f"{prefix}{m.get('total_spent', 0):,.2f} ({m.get('transaction_count', 0)} tx)"), border=0, new_x="LMARGIN", new_y="NEXT")

        return bytes(self.output())


def get_pdf_generator() -> PDFReportGenerator:
    return PDFReportGenerator()
