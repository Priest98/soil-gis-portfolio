"""Write soil_sampling_form.xlsx, an XLSForm usable in Survey123 Connect, KoboToolbox and ODK."""
from pathlib import Path
from openpyxl import Workbook

LGAS = ["Agaie", "Agwara", "Bida", "Borgu", "Bosso", "Chanchaga", "Edati", "Gbako", "Gurara", "Katcha", "Kontagora", "Lapai", "Lavun",
        "Magama", "Mariga", "Mashegu", "Mokwa", "Munya", "Paikoro", "Rafi", "Rijau", "Shiroro", "Suleja", "Tafa", "Wushishi"]
cols = ["type", "name", "label", "hint", "required", "constraint", "constraint_message", "relevant", "calculation", "default", "appearance"]
rows = [
    dict(type="start", name="start"), dict(type="end", name="end"),
    dict(type="date", name="sample_date", label="Sampling date", required="yes", default="today()", constraint=". <= today()", constraint_message="The date cannot be in the future"),
    dict(type="text", name="sampler", label="Sampler's name", required="yes"),
    dict(type="begin group", name="site", label="Site"),
    dict(type="select_one lga", name="lga", label="LGA", required="yes", appearance="minimal"),
    dict(type="integer", name="site_no", label="Site number", required="yes", constraint=". > 0 and . < 10000", constraint_message="Enter 1 to 9999"),
    dict(type="calculate", name="sample_id", calculation="concat(${lga}, '-', ${site_no})"),
    dict(type="note", name="id_note", label="Write this ID on the bag: ${sample_id}"),
    dict(type="geopoint", name="location", label="GPS position at the centre of the plot", hint="Wait for accuracy better than 10 m", required="yes"),
    dict(type="select_one landuse", name="landuse", label="Land use", required="yes"),
    dict(type="text", name="crop", label="Crop now or last season", relevant="${landuse} = 'cropland'"),
    dict(type="select_one slope", name="slope", label="Slope", required="yes"),
    dict(type="select_multiple erosion", name="erosion", label="Erosion signs seen", required="yes", constraint="not(selected(., 'none') and count-selected(.) > 1)", constraint_message="'None' cannot be combined with another sign"),
    dict(type="end group", name="site_end"),
    dict(type="begin group", name="sample", label="Composite sample"),
    dict(type="integer", name="depth_top", label="Top depth (cm)", required="yes", default="0", constraint=". >= 0 and . <= 200", constraint_message="Enter 0 to 200 cm"),
    dict(type="integer", name="depth_bottom", label="Bottom depth (cm)", required="yes", default="20", constraint=". > ${depth_top} and . <= 200", constraint_message="Must be deeper than the top depth, up to 200 cm"),
    dict(type="integer", name="subsamples", label="Number of subsamples mixed", required="yes", hint="Take them in a zigzag across the plot", constraint=". >= 1 and . <= 40", constraint_message="Enter 1 to 40"),
    dict(type="note", name="few_subsamples", label="Fewer than 10 subsamples may not represent the plot. Add more if you can.", relevant="${subsamples} < 10"),
    dict(type="select_one texture", name="texture", label="Texture by feel", required="yes"),
    dict(type="select_one moisture", name="moisture", label="Moisture", required="yes"),
    dict(type="select_one yesno", name="core_taken", label="Bulk density core taken?", required="yes"),
    dict(type="decimal", name="core_volume", label="Core volume (cm³)", relevant="${core_taken} = 'yes'", required="yes", constraint=". > 0 and . <= 1000", constraint_message="Enter up to 1000 cm³"),
    dict(type="end group", name="sample_end"),
    dict(type="image", name="photo_site", label="Photo of the site", required="yes"),
    dict(type="image", name="photo_bag", label="Photo of the labelled bag", required="yes", hint="The ID must be readable"),
    dict(type="text", name="notes", label="Notes", appearance="multiline"),
]
choices = [("lga", x.lower(), x) for x in LGAS]
for lst, items in {
    "landuse": ["Cropland", "Fallow", "Grazing", "Woodland", "Other"], "slope": ["Flat", "Gentle", "Moderate", "Steep"],
    "erosion": ["None", "Sheet", "Rill", "Gully", "Crusting"], "texture": ["Sand", "Loamy sand", "Sandy loam", "Loam", "Clay loam", "Clay"],
    "moisture": ["Dry", "Moist", "Wet"], "yesno": ["Yes", "No"]}.items():
    choices += [(lst, i.lower().replace(" ", "_"), i) for i in items]

wb = Workbook()
ws = wb.active
ws.title = "survey"
ws.append(cols)
for r in rows:
    ws.append([r.get(c) for c in cols])
c = wb.create_sheet("choices")
c.append(["list_name", "name", "label"])
for r in choices:
    c.append(r)
s = wb.create_sheet("settings")
s.append(["form_title", "form_id", "version"])
s.append(["Composite soil sampling", "composite_soil_sampling", "1"])
for w in wb:
    for col in w.columns:
        w.column_dimensions[col[0].column_letter].width = min(46, max(12, max(len(str(x.value or "")) for x in col) + 2))
    w.freeze_panes = "A2"
wb.save(Path(__file__).with_name("soil_sampling_form.xlsx"))
