"""PDF and Excel report generation for GramDrishti AI."""

from datetime import datetime
from io import BytesIO
from typing import Any, Dict, List, Optional

import matplotlib
matplotlib.use("Agg")
from matplotlib.backends.backend_pdf import PdfPages
import matplotlib.pyplot as plt
from openpyxl import Workbook
from openpyxl.styles import Alignment, Color, Font, PatternFill

REPORT_TITLES = {
    "village": "Village-wise Crop Stress Report",
    "farmer": "Farmer-wise Field Analysis Report",
    "crop": "Crop-wise Stress Analysis Report",
    "irrigation": "High-Priority Irrigation Report",
    "comparison": "Village Comparison Report",
    "mandal": "Mandal-level Consolidated Report",
    "historical": "Historical Agricultural Analysis Report",
}


def _scope_description(analytics: Dict[str, Any], location_label: str) -> str:
    f = analytics["filters_applied"]
    d_from = f.get("date_from") or "All Dates"
    d_to = f.get("date_to") or "Present"
    return (
        f"Location: {location_label} | Crop: {f.get('crop_type', 'All')} | "
        f"Date Range: {d_from} to {d_to}"
    )


def _format_water_str(w: Optional[Dict[str, Any]]) -> str:
    if not w or not w.get("calculable"):
        return "Unavailable"
    return f"{w['water_m3']} m³ ({w['water_litres']:,} L)"


def generate_excel_report(
    analytics: Dict[str, Any],
    report_type: str,
    location_label: str,
) -> bytes:
    """Build a multi-sheet formatted Excel workbook (.xlsx) from GramDrishti AI analytics."""
    wb = Workbook()
    title = REPORT_TITLES.get(report_type, "GramDrishti AI Report")
    summary = analytics["summary"]
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    scope = _scope_description(analytics, location_label)

    header_fill = PatternFill("solid", fgColor=Color(rgb="1B4332"))
    sub_fill = PatternFill("solid", fgColor=Color(rgb="E9F5EE"))
    header_font = Font(color="FFFFFF", bold=True, size=11)
    title_font = Font(color="1B4332", bold=True, size=15)
    bold_font = Font(bold=True)

    ws1: Any = wb.active
    ws1.title = "Executive Summary"
    ws1["A1"] = f"GramDrishti AI - {title}"
    ws1["A1"].font = title_font
    ws1["A2"] = f"Generated On: {generated_at}"
    ws1["A3"] = scope
    ws1["A4"] = f"Data Notice: {analytics['data_transparency']['ml_model_notice']}"

    ws1["A6"] = "Summary Metric"
    ws1["B6"] = "Value"
    for cell in (ws1["A6"], ws1["B6"]):
        cell.fill = header_fill
        cell.font = header_font

    kpis = [
        ("Villages Monitored", summary["total_villages"]),
        ("Mandals Monitored", summary["total_mandals"]),
        ("Registered Farmers Monitored", summary["total_farmers"]),
        ("Monitored Fields", summary["total_fields"]),
        ("Total Cultivated Area (Acres)", summary["total_cultivated_acres"]),
        ("High Stress Fields", summary["high_stress_fields"]),
        ("Medium Stress Fields", summary["moderate_stress_fields"]),
        ("Low Stress Fields", summary["low_stress_fields"]),
        ("High Priority Irrigation Cases", summary["high_priority_count"]),
        ("Medium Priority Irrigation Cases", summary["medium_priority_count"]),
        ("Low Priority Irrigation Cases", summary["low_priority_count"]),
        ("Average Soil Moisture (m³/m³)", summary["avg_soil_moisture"] if summary["avg_soil_moisture"] is not None else "N/A"),
    ]
    for idx, (label, val) in enumerate(kpis, start=7):
        ws1[f"A{idx}"] = label
        ws1[f"A{idx}"].font = bold_font
        ws1[f"B{idx}"] = val

    ins_start = 7 + len(kpis) + 2
    ws1[f"A{ins_start}"] = "Automatic Analytical Findings"
    ws1[f"A{ins_start}"].fill = header_fill
    ws1[f"A{ins_start}"].font = header_font
    ws1[f"B{ins_start}"].fill = header_fill
    for idx, ins in enumerate(analytics["insights"], start=ins_start + 1):
        ws1[f"A{idx}"] = f"• {ins}"
        ws1.merge_cells(start_row=idx, start_column=1, end_row=idx, end_column=3)
        ws1[f"A{idx}"].alignment = Alignment(wrap_text=True)

    ws1.column_dimensions["A"].width = 44
    ws1.column_dimensions["B"].width = 24
    ws1.column_dimensions["C"].width = 36

    ws2: Any = wb.create_sheet("Farmer & Field Analysis")
    cols2 = [
        "Urgency Rank", "Farmer ID", "Farmer Name", "Phone", "Field ID", "Field Name",
        "Mandal", "Village", "Crop", "Growth Stage", "Area (Acres)",
        "Stress Level", "Stress Score", "Soil Moisture (m³/m³)",
        "Air Temp (°C)", "Humidity (%)", "Rainfall (mm/day)",
        "Irrigation Priority", "Priority Score", "Recommended Water",
        "Reason for Prioritisation", "Recommended Action", "Observation Date",
    ]
    ws2.append(cols2)
    for c in range(1, len(cols2) + 1):
        cell = ws2.cell(row=1, column=c)
        cell.fill = header_fill
        cell.font = header_font

    records = analytics["field_records"]
    if report_type == "irrigation":
        records = [r for r in records if r["priority_tier"] == "High Priority"] or records

    for r in records:
        ws2.append([
            r["urgency_rank"],
            r["farmer_code"],
            r["farmer_name"],
            r["phone"],
            r["field_code"],
            r["field_name"],
            r["mandal_name"],
            r["village_name"],
            r["crop_type"],
            r["growth_stage"],
            r["area_acres"],
            r["stress_display"],
            r["predicted_stress_index"],
            r["soil_moisture_m3_m3"],
            r["air_temperature_c"],
            r["relative_humidity_pct"],
            r["rainfall_mm_day"],
            r["priority_tier"],
            r["irrigation_priority_score"],
            _format_water_str(r.get("water_recommendation")),
            r["prioritisation_reason"],
            r["recommended_action"],
            r["observation_date"],
        ])

    for col in ws2.columns:
        max_len = max((len(str(c.value or "")) for c in col), default=12)
        ws2.column_dimensions[col[0].column_letter].width = min(max_len + 3, 42)

    ws3: Any = wb.create_sheet("Aggregated Breakdown")
    charts = analytics["charts"]
    if report_type == "mandal":
        headers3 = ["Mandal", "District", "Villages", "Farmers", "Fields", "Area (Acres)", "Low", "Medium", "High", "High Priority Cases", "Avg Stress Score"]
        rows3 = [
            [m["mandal_name"], m["district"], m["total_villages"], m["total_farmers"], m["total_fields"], m["area_acres"], m["low_stress"], m["moderate_stress"], m["high_stress"], m["irrigation_attention"], m["avg_stress_index"]]
            for m in charts["mandal_stress"]
        ]
    elif report_type == "crop":
        headers3 = ["Crop Type", "Fields", "Area (Acres)", "Low", "Medium", "High", "Avg Stress Score", "Avg Soil Moisture", "Avg Priority Score"]
        rows3 = [
            [c["crop_type"], c["total_fields"], c["area_acres"], c["low_stress"], c["moderate_stress"], c["high_stress"], c["avg_stress_index"], c["avg_soil_moisture"], c["avg_priority_score"]]
            for c in charts["crop_stress"]
        ]
    else:
        headers3 = ["Village", "Mandal", "Farmers", "Fields", "Area (Acres)", "Low", "Medium", "High", "High Priority Cases", "Avg Stress Score", "Avg Soil Moisture"]
        rows3 = [
            [v["village_name"], v["mandal_name"], v["total_farmers"], v["total_fields"], v["area_acres"], v["low_stress"], v["moderate_stress"], v["high_stress"], v["high_priority_cases"], v["avg_stress_index"], v["avg_soil_moisture"]]
            for v in charts["village_stress"]
        ]

    ws3.append(headers3)
    for c in range(1, len(headers3) + 1):
        cell = ws3.cell(row=1, column=c)
        cell.fill = sub_fill
        cell.font = Font(color="1B4332", bold=True)
    for row in rows3:
        ws3.append(row)
    for col in ws3.columns:
        max_len = max((len(str(c.value or "")) for c in col), default=12)
        ws3.column_dimensions[col[0].column_letter].width = min(max_len + 4, 30)

    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf.getvalue()


def generate_pdf_report(
    analytics: Dict[str, Any],
    report_type: str,
    location_label: str,
) -> bytes:
    """Build a multi-page PDF report with summary stats, insights, charts, and farmer/field table."""
    title = REPORT_TITLES.get(report_type, "GramDrishti AI Report")
    summary = analytics["summary"]
    charts = analytics["charts"]
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    scope = _scope_description(analytics, location_label)

    buf = BytesIO()
    with PdfPages(buf) as pdf:
        fig = plt.figure(figsize=(11, 8.5))
        ax = fig.add_axes((0.05, 0.05, 0.9, 0.9))
        ax.axis("off")

        ax.text(0.0, 0.96, "GRAMDRISHTI AI — INTELLIGENT CROP STRESS & IRRIGATION DECISION SUPPORT", fontsize=10, fontweight="bold", color="#2D6A4F")
        ax.text(0.0, 0.91, title, fontsize=20, fontweight="bold", color="#1B4332")
        ax.text(0.0, 0.87, scope, fontsize=9.5, color="#374151")
        ax.text(0.0, 0.84, f"Generated: {generated_at}  |  Notice: {analytics['data_transparency']['ml_model_notice']}", fontsize=8.5, color="#6B7280")
        ax.plot([0, 1], [0.82, 0.82], color="#1B4332", linewidth=1.5, transform=ax.transAxes)

        ax.text(0.0, 0.77, "Summary Statistics", fontsize=12, fontweight="bold", color="#1B4332")
        kpi_lines = [
            f"Villages Monitored: {summary['total_villages']}  |  Mandals: {summary['total_mandals']}  |  Farmers: {summary['total_farmers']}",
            f"Fields Monitored: {summary['total_fields']} ({summary['total_cultivated_acres']} acres cultivated)",
            f"Stress Breakdown — High: {summary['high_stress_fields']}  |  Medium: {summary['moderate_stress_fields']}  |  Low: {summary['low_stress_fields']}",
            f"Irrigation Priority — High Priority: {summary['high_priority_count']}  |  Medium: {summary['medium_priority_count']}  |  Low: {summary['low_priority_count']}",
            f"Avg Soil Moisture: {summary['avg_soil_moisture'] if summary['avg_soil_moisture'] is not None else 'N/A'} m³/m³  |  Avg Stress Score: {summary['avg_stress_index'] if summary['avg_stress_index'] is not None else 'N/A'}",
        ]
        y = 0.72
        for line in kpi_lines:
            ax.text(0.02, y, line, fontsize=10, color="#1F2937")
            y -= 0.045

        ax.text(0.0, 0.47, "Key Analytical Findings", fontsize=12, fontweight="bold", color="#1B4332")
        y = 0.42
        for ins in analytics["insights"]:
            wrapped = ins if len(ins) <= 105 else ins[:102] + "..."
            ax.text(0.02, y, f"• {wrapped}", fontsize=9.5, color="#1F2937")
            y -= 0.05

        pdf.savefig(fig, bbox_inches="tight")
        plt.close(fig)

        fig, axes = plt.subplots(2, 2, figsize=(11, 8.5))
        fig.suptitle(f"{title} — Analytical Visuals", fontsize=14, fontweight="bold", color="#1B4332", y=0.98)

        ax1 = axes[0, 0]
        if report_type == "mandal" and charts["mandal_stress"]:
            ax1.bar([m["mandal_name"] for m in charts["mandal_stress"]], [m["avg_stress_index"] for m in charts["mandal_stress"]], color="#2D6A4F")
            ax1.set_title("Mandal-wise Avg Stress Score", fontsize=10, fontweight="bold")
        elif report_type == "crop" and charts["crop_stress"]:
            ax1.bar([c["crop_type"] for c in charts["crop_stress"]], [c["avg_stress_index"] for c in charts["crop_stress"]], color="#2D6A4F")
            ax1.set_title("Crop-wise Avg Stress Score", fontsize=10, fontweight="bold")
        elif charts["village_stress"]:
            ax1.bar([v["village_name"] for v in charts["village_stress"]], [v["avg_stress_index"] for v in charts["village_stress"]], color="#2D6A4F")
            ax1.set_title("Village-wise Avg Stress Score", fontsize=10, fontweight="bold")
        ax1.tick_params(axis="x", rotation=30, labelsize=8)

        ax2 = axes[0, 1]
        sdist = charts["stress_distribution"]
        s_labels = [k for k, v in sdist.items() if v > 0]
        s_vals = [v for v in sdist.values() if v > 0]
        cmap = {"Low": "#2D6A4F", "Medium": "#D97706", "High": "#DC2626"}
        if s_vals:
            ax2.pie(s_vals, labels=s_labels, autopct="%1.0f%%", colors=[cmap.get(k, "#6B7280") for k in s_labels], textprops={"fontsize": 8})
        ax2.set_title("Stress Distribution", fontsize=10, fontweight="bold")

        ax3 = axes[1, 0]
        top_rank = charts["irrigation_ranking"][:8][::-1]
        if top_rank:
            ax3.barh([f"{r['farmer_name']} ({r['field_code']})" for r in top_rank], [r["irrigation_priority_score"] for r in top_rank], color="#1B4332")
            ax3.set_xlim(0, 100)
        ax3.tick_params(axis="y", labelsize=7.5)
        ax3.set_title("Top Irrigation Priority Farmers", fontsize=10, fontweight="bold")

        ax4 = axes[1, 1]
        hist = charts["historical_trends"]
        if hist:
            ax4.plot([h["date"] for h in hist], [h["avg_stress_index"] for h in hist], marker="o", color="#DC2626", label="Avg Stress")
            ax4.plot([h["date"] for h in hist], [h["avg_soil_moisture"] for h in hist], marker="s", color="#1D4ED8", label="Avg Moisture")
            ax4.legend(fontsize=8)
        ax4.tick_params(axis="x", labelsize=8)
        ax4.set_title("Historical Trend", fontsize=10, fontweight="bold")

        plt.tight_layout(rect=(0.0, 0.0, 1.0, 0.94))
        pdf.savefig(fig)
        plt.close(fig)

        records: List[Dict[str, Any]] = analytics["field_records"]
        if report_type == "irrigation":
            records = [r for r in records if r["priority_tier"] == "High Priority"] or records

        page_size = 15
        for start in range(0, max(len(records), 1), page_size):
            chunk = records[start : start + page_size]
            fig, ax = plt.subplots(figsize=(11, 8.5))
            ax.axis("off")
            ax.set_title(f"{title} — Farmer & Field Details ({start + 1}–{start + len(chunk)})", fontsize=12, fontweight="bold", color="#1B4332", loc="left")

            if chunk:
                col_labels = ["Farmer", "Field", "Village", "Crop", "Stress", "Moisture", "Priority", "Water Qty"]
                table_rows = [
                    [
                        r["farmer_name"],
                        r["field_code"],
                        r["village_name"],
                        r["crop_type"],
                        f"{r['stress_display']} ({r['predicted_stress_index']:.2f})",
                        f"{r['soil_moisture_m3_m3']:.3f}",
                        f"{r['priority_tier']} ({r['irrigation_priority_score']:.0f})",
                        _format_water_str(r.get("water_recommendation")),
                    ]
                    for r in chunk
                ]
                tbl = ax.table(cellText=table_rows, colLabels=col_labels, loc="upper center", cellLoc="left")
                tbl.auto_set_font_size(False)
                tbl.set_fontsize(7.5)
                tbl.scale(1.0, 1.45)
                for (row_idx, _col_idx), cell in tbl.get_celld().items():
                    if row_idx == 0:
                        cell.set_facecolor("#1B4332")
                        cell.set_text_props(color="white", fontweight="bold")
                    elif row_idx % 2 == 0:
                        cell.set_facecolor("#F4F7F5")
            else:
                ax.text(0.5, 0.5, "No records available for selected filters.", ha="center", va="center")

            pdf.savefig(fig, bbox_inches="tight")
            plt.close(fig)

    buf.seek(0)
    return buf.getvalue()
