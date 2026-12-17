"""Screen Niger State for places where flood-prone or erosion-prone land coincides with carbon-poor topsoil.

Run fetch.py first. Writes outputs/*.png, lga_screening.csv and results.json.
"""
import json
from pathlib import Path

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch
from rasterio.features import geometry_mask, rasterize
from rasterio.transform import from_origin
from rasterio.warp import Resampling, reproject

HERE = Path(__file__).parent
D, OUT = HERE / "data", HERE / "outputs"
CRS, CELL = "EPSG:32632", 250.0                # UTM 32N, 250 m (the native SoilGrids resolution)
OUT.mkdir(exist_ok=True)

# ------------------------------------------------------------------ study area and grid
adm1 = gpd.read_file(D / "adm1.geojson")
state = adm1[adm1.shapeName == "Niger"].to_crs(CRS)
lga = gpd.read_file(D / "adm2.geojson").to_crs(CRS)
lga = lga[lga.representative_point().within(state.geometry.iloc[0])].sort_values("shapeName").reset_index(drop=True)
x0, y0, x1, y1 = state.total_bounds
W, H = int(np.ceil((x1 - x0) / CELL)), int(np.ceil((y1 - y0) / CELL))
T = from_origin(x0, y1, CELL, CELL)
inside = geometry_mask(state.geometry, (H, W), T, invert=True)


def warp(src, transform, crs="EPSG:4326", how=Resampling.average):
    dst = np.full((H, W), np.nan, "float32")
    reproject(src.astype("float32"), dst, src_transform=transform, src_crs=crs, dst_transform=T,
              dst_crs=CRS, src_nodata=np.nan, dst_nodata=np.nan, resampling=how)
    return dst


def merge(files, func):
    """Tiles do not overlap, so fill one grid from each in turn."""
    out = np.full((H, W), np.nan, "float32")
    for f in files:
        with rasterio.open(f) as s:
            a = warp(func(s.read(1).astype("float32"), s.nodata), s.transform, s.crs)
        out = np.where(np.isnan(out), a, out)
    return out


# ------------------------------------------------------------------ flood: JRC 100-year map, minus permanent water
flood_frac = merge(sorted((D / "flood").glob("*depth.tif")), lambda a, nd: ((a != nd) & (a > 0)).astype("float32"))
water_frac = merge(sorted((D / "flood").glob("*water.tif")), lambda a, nd: ((a != nd) & (a > 0)).astype("float32"))
water = water_frac >= 0.5
land = inside & ~water
flood = land & (flood_frac >= 0.5)

# ------------------------------------------------------------------ topsoil: SoilGrids 2.0, 0-5 cm mean
soil = {}
for v, div in dict(phh2o=10, soc=10, sand=10, silt=10, clay=10).items():
    with rasterio.open(D / "soil" / f"{v}.tif") as s:
        a = s.read(1).astype("float32")
        a[a <= 0] = np.nan
        soil[v] = warp(a / div, s.transform)   # pH, SOC in g/kg, texture in %
land &= ~np.isnan(soil["soc"]) & ~np.isnan(soil["sand"])
flood &= land

# ------------------------------------------------------------------ rainfall: CHIRPS v3, mean annual 2016-2025
with rasterio.open(D / "chirps" / "chirps-v3.0.2016.01.tif") as s:
    win = s.window(3, 7.5, 8, 12).round_offsets().round_lengths()
    ctr = s.window_transform(win)
months = np.zeros((12, int(win.height), int(win.width)))
for m in range(12):
    files = sorted((D / "chirps").glob(f"*.{m + 1:02d}.tif"))
    assert len(files) == 10, (m + 1, len(files))
    for f in files:
        with rasterio.open(f) as s:
            a = s.read(1, window=win)
        assert a.min() >= 0, f
        months[m] += a / 10
rain = warp(months.sum(0), ctr, how=Resampling.bilinear)

# ------------------------------------------------------------------ slope: Copernicus DEM averaged to 90 m first
n = 1200
dem = np.full((5 * n, 5 * n), np.nan, "float32")
for f in (D / "dem").glob("*.tif"):
    la, lo = int(f.name.split("_N")[1][:2]), int(f.name.split("_E")[1][:3])
    with rasterio.open(f) as s:
        dem[(11 - la) * n:(12 - la) * n, (lo - 3) * n:(lo - 2) * n] = s.read(1, out_shape=(n, n), resampling=Resampling.average)
dtr = from_origin(3, 12, 1 / n, 1 / n)
lat = 12 - (np.arange(5 * n) + .5) / n
gy, gx = np.gradient(dem)
theta = np.arctan(np.hypot(gx / (111_320 / n * np.cos(np.radians(lat)))[:, None], gy / (110_600 / n)))
# McCool et al. (1987) slope-steepness factor
S90 = np.where(np.tan(theta) < 0.09, 10.8 * np.sin(theta) + 0.03, 16.8 * np.sin(theta) - 0.5)
S = warp(S90, dtr)
slope = warp(np.degrees(theta), dtr)
elev = warp(dem, dtr)
del dem, gy, gx, theta, S90

# ------------------------------------------------------------------ relative erosion potential = rain x K x S
sa, si, cl, oc = soil["sand"], soil["silt"], soil["clay"], soil["soc"] / 10
sn = 1 - sa / 100
K = ((0.2 + 0.3 * np.exp(-0.0256 * sa * (1 - si / 100))) * (si / (cl + si)) ** 0.3
     * (1 - 0.25 * oc / (oc + np.exp(3.72 - 2.95 * oc)))
     * (1 - 0.7 * sn / (sn + np.exp(-5.51 + 22.9 * sn)))) * 0.1317      # EPIC (Williams 1995), SI units
erosion = np.where(land, rain * K * S, np.nan)
land &= ~np.isnan(erosion)
flood &= land
q = lambda a, p: float(np.nanpercentile(a[land], p))
steep_risk = land & (erosion >= q(erosion, 75))
low_c = land & (soil["soc"] <= q(soil["soc"], 25))
flood_lowc, erosion_lowc = flood & low_c, steep_risk & low_c
km2 = lambda m: float(m.sum() * CELL ** 2 / 1e6)

# ------------------------------------------------------------------ tables
zone = rasterize(((g, i + 1) for i, g in enumerate(lga.geometry)), (H, W), transform=T)
rows = []
for i, name in enumerate(lga.shapeName):
    z = land & (zone == i + 1)
    rows.append(dict(LGA=name, land_km2=km2(z), flood_prone_pct=100 * flood[z].mean(),
                     erosion_top_quartile_pct=100 * steep_risk[z].mean(), low_carbon_pct=100 * low_c[z].mean(),
                     flood_and_low_carbon_km2=km2(flood_lowc & z), erosion_and_low_carbon_km2=km2(erosion_lowc & z),
                     mean_rain_mm=float(rain[z].mean()), mean_SOC_g_kg=float(soil["soc"][z].mean()),
                     mean_pH=float(np.nanmean(soil["phh2o"][z]))))
tab = pd.DataFrame(rows).round(1)
tab.sort_values("flood_and_low_carbon_km2", ascending=False).to_csv(OUT / "lga_screening.csv", index=False)

ph = soil["phh2o"][land]
res = dict(
    state_km2=km2(inside), land_km2=km2(land), permanent_water_km2=km2(inside & water),
    flood_km2=km2(flood), flood_pct=100 * km2(flood) / km2(land),
    low_c_threshold_g_kg=q(soil["soc"], 25), soc_median=q(soil["soc"], 50),
    soc_below_20_pct=100 * float((soil["soc"][land] < 20).mean()),
    ph_p5=float(np.nanpercentile(ph, 5)), ph_p95=float(np.nanpercentile(ph, 95)),
    ph_below_5_5_pct=100 * float((ph < 5.5).mean()),
    rain_min=q(rain, 1), rain_mean=float(rain[land].mean()), rain_max=q(rain, 99),
    wettest_months=[int(i) + 1 for i in np.argsort(months.mean((1, 2)))[::-1][:3]],
    slope_median=q(slope, 50), slope_p95=q(slope, 95),
    flood_lowc_km2=km2(flood_lowc), erosion_lowc_km2=km2(erosion_lowc),
    low_c_share_in_flood_pct=100 * float(low_c[flood].mean()),
    low_c_share_outside_flood_pct=100 * float(low_c[land & ~flood].mean()),
    low_c_share_in_erosion_pct=100 * float(low_c[steep_risk].mean()),
    flood_by_threshold_pct={str(t): 100 * float((flood_frac[land] >= t).mean()) for t in (0.25, 0.5, 0.75)})
for p in (20, 30):      # how far the headline moves if the carbon cut-off moves
    res[f"flood_lowc_km2_at_p{p}"] = km2(flood & (soil["soc"] <= q(soil["soc"], p)))
(OUT / "results.json").write_text(json.dumps(res, indent=2))

# ------------------------------------------------------------------ maps
ext = (x0, x0 + W * CELL, y1 - H * CELL, y1)


def base(title, source):
    fig, ax = plt.subplots(figsize=(8.6, 7), dpi=150)
    ax.set_title(title, loc="left", fontsize=13, weight="bold")
    fig.text(.02, .015, source, fontsize=7.5, color="#444")
    return fig, ax


def finish(fig, ax, name, top=8):
    lga.boundary.plot(ax=ax, color="#555", lw=.5)
    state.boundary.plot(ax=ax, color="black", lw=1.1)
    for g, t in zip(lga.geometry, lga.shapeName):
        if g.area > 7e8:
            p = g.representative_point()
            ax.annotate(t, (p.x, p.y), ha="center", fontsize=6.5, color="#111",
                        bbox=dict(boxstyle="round,pad=.12", fc="white", ec="none", alpha=.6))
    ax.plot([x0 + 10e3, x0 + 60e3], [y1 - H * CELL + 8e3] * 2, "k-", lw=3)
    ax.text(x0 + 35e3, y1 - H * CELL + 12e3, "50 km", ha="center", fontsize=8)
    ax.set_xlim(ext[0] - 5e3, ext[1] + 5e3)
    ax.set_ylim(ext[2] - 5e3, ext[3] + 5e3)
    ax.set_axis_off()
    fig.tight_layout(rect=(0, .03, 1, 1))
    fig.savefig(OUT / name)
    plt.close(fig)


def continuous(arr, title, label, cmap, name, source):
    fig, ax = base(title, source)
    im = ax.imshow(np.where(land, arr, np.nan), extent=ext, cmap=cmap, vmin=q(arr, 2), vmax=q(arr, 98), interpolation="nearest")
    fig.colorbar(im, ax=ax, shrink=.55, label=label)
    finish(fig, ax, name)


def categories(cls, colours, labels, title, name, source):
    fig, ax = base(title, source)
    ax.imshow(np.ma.masked_less(cls, 0), extent=ext, cmap=ListedColormap(colours), vmin=-.5, vmax=len(colours) - .5, interpolation="nearest")
    ax.legend(handles=[Patch(color=c, label=l) for c, l in zip(colours, labels)], loc="lower left", bbox_to_anchor=(0, .07), fontsize=8, frameon=False)
    finish(fig, ax, name)


continuous(rain, "Mean annual rainfall, 2016-2025", "mm per year", "YlGnBu", "rainfall.png", "Data: CHIRPS v3.0 (UCSB Climate Hazards Center).")
continuous(soil["soc"], "Topsoil organic carbon, 0-5 cm", "g per kg", "YlOrBr", "soil_carbon.png", "Data: SoilGrids 2.0 (ISRIC), modelled mean.")
c = np.full((H, W), -1)
c[land] = 0
c[steep_risk] = 1
c[flood] = 2
c[inside & water] = 3
categories(c, ["#efece4", "#d99a5b", "#3f7fb5", "#16324f"],
           ["Other land", "Top quarter for erosion potential", "Flood-prone (100-year)", "Permanent water"],
           "Flood-prone and erosion-prone land", "hazards.png",
           "Data: JRC CEMS-GloFAS flood hazard; Copernicus DEM GLO-30; CHIRPS v3.0; SoilGrids 2.0. Flood shown over erosion.")
c[land] = 0
c[low_c] = 1
c[erosion_lowc] = 2
c[flood_lowc] = 3
c[inside & water] = 4
categories(c, ["#f4f2ec", "#e6d9b8", "#c8702f", "#b01f4b", "#16324f"],
           ["Other land", "Carbon-poor topsoil only", "Carbon-poor + erosion-prone", "Carbon-poor + flood-prone", "Permanent water"],
           "Where carbon-poor topsoil meets water hazards", "coincidence.png",
           "Carbon-poor = lowest quarter of the state. Data: JRC, SoilGrids 2.0, CHIRPS v3.0, Copernicus DEM.")
print(json.dumps(res, indent=1))
print(tab.sort_values("flood_and_low_carbon_km2", ascending=False).to_string(index=False))
