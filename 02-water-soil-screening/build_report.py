"""Build report.pdf from outputs/. Every figure in the text is read from results.json or the LGA table."""
import json
from pathlib import Path

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

H = Path(__file__).parent
O = H / "outputs"
r = json.loads((O / "results.json").read_text())
t = pd.read_csv(O / "lga_screening.csv")
body = ParagraphStyle("b", fontName="Helvetica", fontSize=10.5, leading=15, spaceAfter=8, alignment=TA_LEFT)
small = ParagraphStyle("s", parent=body, fontSize=8.5, leading=11.5, textColor=colors.HexColor("#444444"))
h1 = ParagraphStyle("h1", parent=body, fontName="Helvetica-Bold", fontSize=19, leading=24, spaceAfter=4)
h2 = ParagraphStyle("h2", parent=body, fontName="Helvetica-Bold", fontSize=13, leading=17, spaceBefore=10, spaceAfter=5)
th = ParagraphStyle("th", parent=small, fontName="Helvetica-Bold", textColor=colors.black, spaceAfter=0)
td = ParagraphStyle("td", parent=small, textColor=colors.black, spaceAfter=0)
P = lambda s, st=body: Paragraph(s, st)
k = lambda v: f"{v:,.0f}"


def table(head, rows, widths):
    x = Table([[P(c, th) for c in head]] + [[P(str(c), td) for c in q] for q in rows], colWidths=[w * cm for w in widths], repeatRows=1)
    x.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, 0), .9, colors.black), ("LINEBELOW", (0, 1), (-1, -1), .3, colors.HexColor("#cccccc")),
                           ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 2)]))
    return x


def fig(name, caption, w=12.4):
    return KeepTogether([Image(str(O / name), width=w * cm, height=w * cm * 7 / 8.6), P(caption, small)])


fl = t.sort_values("flood_prone_pct", ascending=False).head(6)
er = t.sort_values("erosion_and_low_carbon_km2", ascending=False).head(6)
ratio = r["low_c_share_outside_flood_pct"] / r["low_c_share_in_flood_pct"]
f1, f2, f3 = fl.LGA.iloc[:3]
e1, e2, e3 = er.LGA.iloc[:3]
s = [
    P("Water and soil screening of Niger State, Nigeria", h1),
    P("Abdulrasaq Adam Olayinka. Independent desk study using open data. Not client work, and no field verification.", small),
    P("Summary", h2),
    P(f"Flooding and carbon-poor topsoil are mostly separate problems in Niger State. About {k(r['flood_km2'])} km² "
      f"({r['flood_pct']:.1f}% of land) lies in the modelled 100-year flood zone, and only {k(r['flood_lowc_km2'])} km² of that is also carbon-poor. "
      f"Carbon-poor topsoil is about {ratio:.0f} times less common inside the flood zone than outside it."),
    P(f"The larger overlap is with erosion. Some {k(r['erosion_lowc_km2'])} km² is both carbon-poor and in the top quarter of the state for "
      f"erosion potential, with the most in {e1}, {e2} and {e3}. Flood constraints concentrate in {f1}, {f2} and {f3}. "
      "The two groups need different follow-up."),
    P("1. Purpose and scope", h2),
    P("The study asks where water hazards and weak topsoil occur together, so that field checks can be sent to the right places first. "
      "It covers the 25 Local Government Areas (LGAs) of the state on a 250 m grid. It is a screening exercise: it ranks areas for checking and does not assess any site."),
    P("2. Data and method", h2),
    table(["Layer", "Source", "How it was used"], [
        ["Flood-prone land", "JRC CEMS-GloFAS global river flood hazard maps, 100-year return period, 90 m", "A cell is flood-prone when at least half of it is inundated. Permanent water is removed."],
        ["Topsoil carbon, pH, texture", "SoilGrids 2.0 (ISRIC), 0-5 cm mean, 250 m", f"Carbon-poor means the lowest quarter of the state, at or below {r['low_c_threshold_g_kg']:.1f} g/kg."],
        ["Rainfall", "CHIRPS v3.0, monthly, 2016-2025, about 5 km", "Ten-year mean annual total."],
        ["Slope", "Copernicus DEM GLO-30, averaged to 90 m", "Slope-steepness factor of McCool et al. (1987)."],
        ["Boundaries", "geoBoundaries gbOpen, ADM1 and ADM2", "State outline and LGA totals."]], [3.4, 6.3, 7.1]),
    Spacer(1, 8),
    P("Erosion potential is rainfall × soil erodibility (the EPIC equation, from SoilGrids texture and carbon) × slope steepness. It is a relative index. "
      "It leaves out slope length, plant cover and conservation practice, so it ranks land by its physical setting and does not estimate soil loss in tonnes."),
    P("3. Baseline", h2),
    P(f"<b>Rainfall</b> averages {k(r['rain_mean'])} mm a year and ranges from about {k(r['rain_min'])} to {k(r['rain_max'])} mm, rising towards the east. July to September are the wettest months."),
    P(f"<b>Terrain</b> is gentle. Median slope is {r['slope_median']:.1f}° and 95% of land is below {r['slope_p95']:.1f}°. The steeper ground is mainly in the east."),
    P(f"<b>Topsoil carbon</b> is low almost everywhere: {r['soc_below_20_pct']:.0f}% of land is below 20 g/kg, with a median of {r['soc_median']:.1f} g/kg."),
    P(f"<b>Acidity</b> does not stand out in this dataset. SoilGrids puts 90% of land between pH {r['ph_p5']:.1f} and {r['ph_p95']:.1f}, and under 1% below pH 5.5. "
      "Modelled means smooth out local extremes, so acid fields may still exist. Acidity was therefore not used as a constraint."),
    fig("rainfall.png", "Figure 1. Mean annual rainfall, 2016-2025.", 11),
    P("4. Constraints", h2),
    P(f"Flood-prone land follows the Niger and Kaduna rivers and their lower tributaries. {f1} is the most constrained LGA, with {fl.flood_prone_pct.iloc[0]:.0f}% of its land in the 100-year zone."),
    fig("hazards.png", "Figure 2. Flood-prone land and the top quarter of the state for erosion potential."),
    table(["LGA", "Land (km²)", "Flood-prone (%)", "Carbon-poor (%)", "Both (km²)"],
          [[a.LGA, k(a.land_km2), f"{a.flood_prone_pct:.1f}", f"{a.low_carbon_pct:.1f}", f"{a.flood_and_low_carbon_km2:.1f}"] for a in fl.itertuples()], [4.2, 3.1, 3.3, 3.3, 2.9]),
    P("Table 1. The six LGAs with the largest flood-prone share.", small),
    fig("coincidence.png", "Figure 3. Carbon-poor topsoil and where it overlaps each hazard."),
    table(["LGA", "Land (km²)", "Top-quarter erosion (%)", "Carbon-poor (%)", "Both (km²)"],
          [[a.LGA, k(a.land_km2), f"{a.erosion_top_quartile_pct:.1f}", f"{a.low_carbon_pct:.1f}", k(a.erosion_and_low_carbon_km2)] for a in er.itertuples()], [4.2, 3.1, 3.8, 3.3, 2.4]),
    P("Table 2. The six LGAs with the most land that is both erosion-prone and carbon-poor. The full table is in outputs/lga_screening.csv.", small),
    P("5. Risks and how sure the results are", h2),
    P(f"<b>The flood area depends on the cut-off.</b> Counting cells that are at least 25% inundated gives {r['flood_by_threshold_pct']['0.25']:.1f}% of land, and at least 75% gives {r['flood_by_threshold_pct']['0.75']:.1f}%. "
      f"The overlap with carbon-poor soil stays small when the carbon cut-off moves: {k(r['flood_lowc_km2_at_p20'])} km² for the lowest fifth and {k(r['flood_lowc_km2_at_p30'])} km² for the lowest 30%."),
    P("<b>Small streams and dam operation are not covered.</b> The JRC maps model river flooding only. Flash floods, poor drainage in towns and releases from the Kainji, Jebba and Shiroro dams need local data."),
    P("<b>The soil layer is modelled.</b> SoilGrids predicts soil from satellite, climate and terrain data. Terrain influences both the carbon map and the hazard maps, so part of the pattern between them may come from the model."),
    P("<b>The quarters are relative.</b> By definition a quarter of the state is carbon-poor and a quarter erosion-prone. These labels compare places within Niger State and are not pass or fail limits."),
    P("6. Recommendations", h2),
    P(f"<b>Check flood extent on the ground first in {f1}, {f2} and {f3}</b>, using local flood records and community accounts of recent high-water marks."),
    P(f"<b>Sample topsoil in {e1}, {e2} and {e3}</b>, within the mapped overlap, to test whether carbon is as low as modelled before any soil-conservation work is planned."),
    P("<b>Add land cover.</b> Cropland on erosion-prone ground matters more than the same ground under trees, and that would sharpen the erosion ranking most."),
    P("Sources", h2),
    P("Baugh et al., Global river flood hazard maps, European Commission Joint Research Centre. Poggio et al. (2021), SoilGrids 2.0, SOIL 7, 217-240. "
      "CHIRPS v3.0, Climate Hazards Center, UC Santa Barbara. Copernicus DEM GLO-30, ESA and Airbus. Runfola et al. (2020), geoBoundaries, PLoS ONE 15(4). "
      "McCool et al. (1987), Transactions of the ASAE 30(5). Williams (1995), the EPIC model. Code: fetch.py, analyse.py and build_report.py in this folder.", small),
]


def foot(c, d):
    c.setFont("Helvetica", 8)
    c.setFillGray(.4)
    c.drawString(2.1 * cm, 1.2 * cm, "Independent analysis of open data")
    c.drawRightString(A4[0] - 2.1 * cm, 1.2 * cm, str(d.page))


SimpleDocTemplate(str(H / "report.pdf"), pagesize=A4, leftMargin=2.1 * cm, rightMargin=2.1 * cm, topMargin=1.9 * cm, bottomMargin=2 * cm,
                  title="Water and soil screening of Niger State", author="Abdulrasaq Adam Olayinka").build(s, onFirstPage=foot, onLaterPages=foot)
