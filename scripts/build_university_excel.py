"""Build evaluation/university_scoring.xlsx from the verified NIRF 2025 dataset."""
from pathlib import Path
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill, Border, Side

OUT_PATH = Path(__file__).resolve().parents[1] / "evaluation" / "university_scoring.xlsx"
OUT_PATH.parent.mkdir(parents=True, exist_ok=True)

ROWS = [
    (1, "Amrita Vishwa Vidyapeetham", "Tamil Nadu", "https://www.amrita.edu", "Deemed-to-be University (UGC)", 8, 64.3, 10, 74.3, "TLR 76.85, GO 81.91, OI 71.42; verified School of Artificial Intelligence (B.Tech AI & DS across campuses)."),
    (2, "BITS Pilani", "Rajasthan", "https://www.bits-pilani.ac.in", "Deemed-to-be University (UGC / IoE)", 7, 64.7, 6, 70.7, "Highest RPC in group (63.27), TLR 72.16, GO 77.74; Amaravati AI+ Campus announced (+6 partial bonus, 2027-28 intake)."),
    (3, "Manipal Academy of Higher Education", "Karnataka", "https://manipal.edu", "Deemed-to-be University (UGC / IoE)", 3, 65.8, 0, 65.8, "Highest base score (65.8), led by TLR 79.44, RPC 61.76, Perception 44.19. No standalone AI school bonus applied (unverified)."),
    (4, "Vellore Institute of Technology", "Tamil Nadu", "https://vit.ac.in", "Deemed-to-be University (UGC)", 14, 63.3, 0, 63.3, "Highest Perception (58.81), GO 83.42, RPC 59.53; TLR 60.55 weakest in top 5. Provisional (no AI bonus applied)."),
    (5, "SRM Institute of Science & Technology", "Tamil Nadu", "https://www.srmist.edu.in", "Deemed-to-be University (UGC)", 11, 62.0, 0, 62.0, "Highest GO in top 5 (82.47), balanced RPC 54.56 and TLR 70.31. Provisional (no AI bonus applied)."),
    (6, "Saveetha Institute of Medical & Technical Sciences", "Tamil Nadu", "https://www.saveetha.com", "Deemed-to-be University (UGC)", 13, 61.0, 0, 61.0, "Strong NIRF base score; note medical-heavy portfolio may elevate TLR/RPC."),
    (7, "Siksha 'O' Anusandhan", "Odisha", "https://www.soa.ac.in", "Deemed-to-be University (UGC)", 15, 60.5, 0, 60.5, "Strong multidisciplinary research base in eastern India."),
    (8, "KIIT (Kalinga Institute of Industrial Technology)", "Odisha", "https://kiit.ac.in", "Deemed-to-be University (UGC / IoE)", 17, 58.7, 0, 58.7, "Large residential campus scale and strong engineering intake."),
    (9, "Chandigarh University", "Punjab", "https://www.cuchd.in", "State Private University (UGC)", 19, 58.1, 0, 58.1, "Strong NIRF rise; large student scale and industry-aligned programmes."),
    (10, "JSS Academy of Higher Education & Research", "Karnataka", "https://jssuni.edu.in", "Deemed-to-be University (UGC)", 21, 56.6, 0, 56.6, "Enters top 25 on recomputed NIRF 2025 base score."),
    (11, "Symbiosis International", "Maharashtra", "https://www.siu.edu.in", "Deemed-to-be University (UGC)", 24, 56.5, 0, 56.5, "Strong multi-campus digital presence and applied AI research unit (SCAAI)."),
    (12, "Lovely Professional University", "Punjab", "https://www.lpu.in", "State Private University (UGC)", 31, 56.1, 0, 56.1, "High student volume; strong use case for scalable self-service syllabus Q&A."),
    (13, "Amity University", "Uttar Pradesh", "https://www.amity.edu", "State Private University (UGC)", 22, 55.7, 0, 55.7, "Large multi-campus network; AI-focused research initiatives."),
    (14, "Thapar Institute of Engineering & Technology", "Punjab", "https://www.thapar.edu", "Deemed-to-be University (UGC)", 26, 55.6, 0, 55.6, "Strong engineering reputation and northern India corporate ties."),
    (15, "KL Education Foundation (KL University)", "Andhra Pradesh", "https://www.kluniversity.in", "Deemed-to-be University (UGC)", 26, 55.0, 0, 55.0, "Established CSE/AI/DS programmes and research groups."),
    (16, "Kalasalingam Academy of Research and Education", "Tamil Nadu", "https://klu.ac.in", "Deemed-to-be University (UGC)", 28, 54.8, 0, 54.8, "Solid NIRF 2025 University category standing."),
    (17, "SASTRA Deemed University", "Tamil Nadu", "https://www.sastra.edu", "Deemed-to-be University (UGC)", 29, 54.4, 0, 54.4, "Strong engineering & computing focus in Tamil Nadu."),
    (18, "Dr. D. Y. Patil Vidyapeeth, Pune", "Maharashtra", "https://dpu.edu.in", "Deemed-to-be University (UGC)", 41, 52.7, 0, 52.7, "Multidisciplinary institution with growing digital learning adoption."),
    (19, "Graphic Era University", "Uttarakhand", "https://www.geu.ac.in", "Deemed-to-be University (UGC)", 48, 52.3, 0, 52.3, "Strong regional engineering & AI computing presence."),
    (20, "UPES", "Uttarakhand", "https://www.upes.ac.in", "State Private University (UGC)", 45, 51.4, 0, 51.4, "Industry-co-designed CS/AI programmes and online/hybrid learning."),
    (21, "Datta Meghe Institute of Higher Education & Research", "Maharashtra", "https://www.dmiher.edu.in", "Deemed-to-be University (UGC)", 49, 50.4, 0, 50.4, "Enters top 25 on recomputed NIRF 2025 base score; medical-heavy portfolio caveat applies."),
    (22, "Christ University", "Karnataka", "https://christuniversity.in", "Deemed-to-be University (UGC)", 63, 49.9, 0, 49.9, "Large Bengaluru campus with Centre for Artificial Intelligence."),
    (23, "Sathyabama Institute of Science & Technology", "Tamil Nadu", "https://www.sathyabama.ac.in", "Deemed-to-be University (UGC)", 53, 49.6, 0, 49.6, "Established engineering university in Chennai."),
    (24, "NMIMS", "Maharashtra", "https://www.nmims.edu", "Deemed-to-be University (UGC)", 52, 48.9, 0, 48.9, "Strong urban footprint, engineering & management programmes."),
    (25, "Manipal University Jaipur", "Rajasthan", "https://jaipur.manipal.edu", "State Private University (UGC)", 58, 48.1, 0, 48.1, "48.09 vs Shiv Nadar 48.06 (effectively tied for 25th)."),
]

FEATURES = [
    ("Research & Professional Practice (RPC)", "30%", "Publications, patents and funded projects — best public proxy for AI research capacity."),
    ("Teaching, Learning & Resources (TLR)", "25%", "Faculty strength, labs and academic infrastructure."),
    ("Perception", "20%", "Academic and employer reputation — attracts industry AI partners."),
    ("Graduation Outcomes (GO)", "15%", "Placements, higher studies and median salary."),
    ("Outreach & Inclusivity (OI)", "10%", "Access across regions and student groups."),
    ("Verified Dedicated AI School (Bonus)", "up to +10", "Standalone AI school or verified B.Tech AI programme (+10 full, +6 announced/upcoming)."),
]

LIMITS = [
    ("Provisional ranking", "The AI bonus is the weakest feature, since only Amrita (+10) and BITS (+6) were verified under this pass. Treat ranks 3-25 as provisional."),
    ("Unscored data", "Compute/GPU capacity, AI curriculum depth, industry partnerships and AI-specific placements are not consistently available in NIRF 2025."),
    ("Medical bias", "Saveetha, SRM, Manipal and Datta Meghe are medical-heavy, which may inflate their TLR and RPC sub-scores."),
    ("Missing AI-first universities", "Bennett, Shoolini, Universal AI and MIT-ADT run AI schools but were outside the NIRF top 100 dataset or not scored here."),
    ("Stale source", "NIRF 2025 (University category) is the latest official edition; NIRF 2026 was held back by the Madras High Court. Re-run once released."),
    ("Borderline cutoff", "Shiv Nadar University scored 48.06 vs Manipal University Jaipur 48.09 (effectively tied at 25th). Next below: Sri Ramachandra (48.0), Jain (47.9), Bharati Vidyapeeth (47.6)."),
]


def main():
    wb = openpyxl.Workbook()

    navy_fill = PatternFill("solid", fgColor="1B365D")
    sub_fill = PatternFill("solid", fgColor="EEF2F6")
    top5_fill = PatternFill("solid", fgColor="FEF9E7")
    white_font = Font(color="FFFFFF", bold=True, size=11)
    bold_font = Font(bold=True, size=10)
    thin = Side(border_style="thin", color="CBD5E1")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    # Sheet 1: Top 25 Universities
    ws = wb.active
    ws.title = "Top 25 Universities"
    ws.merge_cells("A1:J1")
    ws["A1"] = "CampusLens — Part C: Top 25 Private Universities in India (NIRF 2025 + Verified AI Bonus)"
    ws["A1"].font = Font(bold=True, size=13, color="1B365D")
    ws.merge_cells("A2:J2")
    ws["A2"] = "Formula: Base = 0.30*RPC + 0.25*TLR + 0.20*Perception + 0.15*GO + 0.10*OI  |  Total = Base + AI Bonus  |  Source: NIRF 2025 University Category (latest official edition)"
    ws["A2"].font = Font(italic=True, size=10, color="475569")

    headers = [
        "Rank",
        "University",
        "State",
        "Official Website",
        "Private / Deemed Status",
        "NIRF 2025 Univ. Rank",
        "Base Score",
        "AI Bonus",
        "Total Score",
        "Justification / Notes (Public Fact vs Judgement)",
    ]
    for col, h in enumerate(headers, start=1):
        cell = ws.cell(row=4, column=col, value=h)
        cell.fill = navy_fill
        cell.font = white_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border

    for i, r in enumerate(ROWS):
        row_idx = 5 + i
        for col, val in enumerate(r, start=1):
            c = ws.cell(row=row_idx, column=col, value=val)
            c.border = border
            c.alignment = Alignment(
                vertical="center",
                wrap_text=True,
                horizontal="center" if col in (1, 6, 7, 8, 9) else "left",
            )
            if i < 5:
                c.fill = top5_fill
            if col in (1, 2, 9):
                c.font = bold_font

    widths = [7, 38, 16, 28, 30, 14, 12, 10, 12, 54]
    for idx, w in enumerate(widths, start=1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = w
    ws.row_dimensions[4].height = 30
    ws.freeze_panes = "A5"

    # Sheet 2: Scoring & Limitations
    ws2 = wb.create_sheet("Methodology & Limits")
    ws2["A1"] = "Scoring Framework (NIRF 2025 Base + AI Bonus)"
    ws2["A1"].font = Font(bold=True, size=12, color="1B365D")
    for col, h in enumerate(["Feature", "Weight", "Rationale for AI-Enabled Campus Fit"], start=1):
        c = ws2.cell(row=3, column=col, value=h)
        c.fill = navy_fill
        c.font = white_font
        c.border = border
    for i, row in enumerate(FEATURES):
        for col, val in enumerate(row, start=1):
            c = ws2.cell(row=4 + i, column=col, value=val)
            c.border = border
            c.alignment = Alignment(wrap_text=True, vertical="center")
            if col == 1:
                c.font = bold_font

    start_lim = 12
    ws2.cell(row=start_lim, column=1, value="Documented Limitations & Caveats").font = Font(
        bold=True, size=12, color="1B365D"
    )
    for col, h in enumerate(["Limitation", "Details"], start=1):
        c = ws2.cell(row=start_lim + 1, column=col, value=h)
        c.fill = sub_fill
        c.font = bold_font
        c.border = border
    ws2.merge_cells(start_row=start_lim + 1, start_column=2, end_row=start_lim + 1, end_column=3)
    for i, (k, v) in enumerate(LIMITS):
        rr = start_lim + 2 + i
        c1 = ws2.cell(row=rr, column=1, value=k)
        c1.font = bold_font
        c1.border = border
        c1.alignment = Alignment(wrap_text=True, vertical="top")
        ws2.merge_cells(start_row=rr, start_column=2, end_row=rr, end_column=3)
        c2 = ws2.cell(row=rr, column=2, value=v)
        c2.border = border
        c2.alignment = Alignment(wrap_text=True, vertical="top")
        ws2.cell(row=rr, column=3).border = border

    ws2.column_dimensions["A"].width = 36
    ws2.column_dimensions["B"].width = 16
    ws2.column_dimensions["C"].width = 76

    # Sheet 3: Top 5 Sources & Notes
    ws3 = wb.create_sheet("Top 5 & References")
    ws3["A1"] = "Reference Links & Top 5 Product-Fit Notes"
    ws3["A1"].font = Font(bold=True, size=12, color="1B365D")
    refs = [
        ("NIRF 2025 Status / NIRF 2026 Hold", "https://www.educationtimes.com/news-nirf-ranking-2026-madras-hc-clears-legal-hurdle-when-will-india-rankings-be-released/articleshow/137001359.cms"),
        ("BITS Pilani Amaravati AI+ Campus (2027-28)", "https://www.fortuneindia.com/business-news/bits-pilanis-amaravati-ai-campus-to-admit-students-from-2027-offer-ai-major-programmes-across-disciplines/177622"),
        ("Amrita School of Artificial Intelligence", "https://www.amrita.edu/school/artificial-intelligence/"),
        ("Manipal Academy of Higher Education", "https://manipal.edu"),
        ("Vellore Institute of Technology", "https://vit.ac.in"),
        ("SRM Institute of Science & Technology", "https://www.srmist.edu.in"),
    ]
    for col, h in enumerate(["Reference", "Public URL"], start=1):
        c = ws3.cell(row=3, column=col, value=h)
        c.fill = navy_fill
        c.font = white_font
        c.border = border
    for i, (k, u) in enumerate(refs):
        c1 = ws3.cell(row=4 + i, column=1, value=k)
        c2 = ws3.cell(row=4 + i, column=2, value=u)
        c1.border = border
        c2.border = border
    ws3.column_dimensions["A"].width = 44
    ws3.column_dimensions["B"].width = 96

    wb.save(str(OUT_PATH))
    print(f"Saved {OUT_PATH}")


if __name__ == "__main__":
    main()
