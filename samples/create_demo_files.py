import os
import pymupdf as fitz


def _save_pdf(path: str, pages: list[str]) -> None:
    doc = fitz.open()
    for text in pages:
        page = doc.new_page()
        page.insert_textbox(fitz.Rect(50, 50, 545, 780), text, fontsize=11)
    doc.save(path)
    doc.close()


def main() -> None:
    out_dir = os.path.dirname(os.path.abspath(__file__))

    cbc_jan = (
        "REPORTVAANI SYNTHETIC DIAGNOSTIC LAB REPORT (NON-PHI DEMO)\n"
        "Patient Name: Demo Patient A  |  Age/Sex: 42 / M\n"
        "Report Date: 2026-01-15\n"
        "---------------------------------------------------------------------\n"
        "COMPLETE BLOOD COUNT (CBC) & DIABETES PANEL\n"
        "Hemoglobin (Hb): 11.2 g/dL   Reference Range: 13.0 - 17.0\n"
        "WBC Count: 7800 /uL          Reference Range: 4000 - 11000\n"
        "Platelets: 245000 /uL        Reference Range: 150000 - 450000\n"
        "HbA1c: 6.8 %                 Reference Range: 4.0 - 5.6\n"
        "---------------------------------------------------------------------\n"
        "Note: Synthetic sample for testing ReportVaani.\n"
    )
    _save_pdf(os.path.join(out_dir, "CBC_Report_Jan_2026.pdf"), [cbc_jan])

    cbc_nov = (
        "REPORTVAANI SYNTHETIC DIAGNOSTIC LAB REPORT (NON-PHI DEMO)\n"
        "Patient Name: Demo Patient A  |  Age/Sex: 42 / M\n"
        "Report Date: 2026-11-20\n"
        "---------------------------------------------------------------------\n"
        "COMPLETE BLOOD COUNT (CBC) & DIABETES PANEL (FOLLOW-UP)\n"
        "Hemoglobin (Hb): 13.4 g/dL   Reference Range: 13.0 - 17.0\n"
        "WBC Count: 7200 /uL          Reference Range: 4000 - 11000\n"
        "Platelets: 260000 /uL        Reference Range: 150000 - 450000\n"
        "HbA1c: 6.1 %                 Reference Range: 4.0 - 5.6\n"
        "---------------------------------------------------------------------\n"
        "Note: Synthetic follow-up sample for testing ReportVaani Compare Reports.\n"
    )
    _save_pdf(os.path.join(out_dir, "CBC_Report_Nov_2026.pdf"), [cbc_nov])

    rental_p1 = (
        "RESIDENTIAL RENTAL AGREEMENT (SYNTHETIC DEMO)\n"
        "Effective Date: 2026-02-01\n\n"
        "Landlord: Sri Venkateswara Rao\n"
        "Tenant: Smt. Ananya Sharma\n\n"
        "1. Term: This rental agreement is valid for 11 months from 01/02/2026 to 31/12/2026.\n"
        "2. Monthly Rent: The Tenant shall pay Rs. 18,000 per month on or before the 5th of each month.\n"
        "3. Security Deposit: The Tenant has paid a refundable Security Deposit of Rs. 50,000.\n"
    )
    rental_p2 = (
        "RESIDENTIAL RENTAL AGREEMENT - PAGE 2\n\n"
        "4. Notice Period: Either party must give a written Notice Period of 30 days before termination.\n"
        "5. Maintenance & Utilities: Electricity and water bills shall be paid directly by the Tenant.\n"
        "6. Jurisdiction: Any disputes under this agreement shall be subject to Hyderabad Civil Courts.\n"
    )
    _save_pdf(os.path.join(out_dir, "House_Rental_Agreement_Sample.pdf"), [rental_p1, rental_p2])
    print("Generated 3 synthetic demo PDFs in samples/")


if __name__ == "__main__":
    main()
