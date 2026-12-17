"""Scripted soil degradation-hazard mapping.

points (CSV/XLSX) -> indicator scores -> Land Degradation Index (LDI)
                  -> IDW rasters (GeoTIFF) -> classified maps (PNG) + cross-validation report

    python soilhazard.py data/synthetic_points.csv --out outputs
"""
from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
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
from rasterio.features import geometry_mask
from rasterio.transform import from_origin
from scipy.spatial import cKDTree

CRS_GEO, CRS_METRIC = "EPSG:4326", "EPSG:32632"   # WGS84, UTM zone 32N
SLOPE = 2.5                                        # steepness b of the scoring curve
BREAKS = (0.33, 0.66)                              # LDI class limits
CLASSES = ("Not Degraded", "Moderately Degraded", "Highly Degraded")
COLOURS = ("#4c9a5f", "#f0c24b", "#c0432f")


@dataclass(frozen=True)
class Indicator:
    column: str
    x0: float        # threshold at which the curve gives 0.5
    direction: str   # "more" is better, "less" is better, or "optimum" at x0


INDICATORS = {
    "pH": Indicator("pH H2O", 6.5, "optimum"),
    "OC": Indicator("Org. C (%)", 2.0, "more"),
    "TN": Indicator("Total N (%)", 0.15, "more"),
    "AvP": Indicator("Avail. P (mg/kg)", 10.0, "more"),
    "BD": Indicator("BD (g/cm3)", 1.6, "less"),
    "AS": Indicator("Agg. Stab. (%)", 40.0, "more"),
}


# ---------------------------------------------------------------- scoring
def curve(x, x0, b):
    """Sigmoidal score S = 1 / (1 + (x / x0)^b). b < 0: more is better. b > 0: less is better."""
    x = np.maximum(np.asarray(x, float), 1e-9)     # zero concentrations score 0, not a division error
    return 1.0 / (1.0 + (x / x0) ** b)


def score(x, ind: Indicator, rescale_optimum: bool = False):
    """Score one indicator from 0 (worst) to 1 (best).

    An "optimum" indicator peaks at x0, where the raw curve equals 0.5. With
    rescale_optimum=True it is doubled, so a soil exactly at the optimum scores 1.0.
    """
    x = np.asarray(x, float)
    if ind.direction == "more":
        return curve(x, ind.x0, -SLOPE)
    if ind.direction == "less":
        return curve(x, ind.x0, SLOPE)
    s = np.where(x <= ind.x0, curve(x, ind.x0, -SLOPE), curve(x, ind.x0, SLOPE))
    return 2.0 * s if rescale_optimum else s


def add_ldi(df: pd.DataFrame, rescale_optimum: bool = False) -> pd.DataFrame:
    """Append S_<indicator>, SQI (equal-weight mean), LDI = 1 - SQI, and the hazard class."""
    out = df.copy()
    for key, ind in INDICATORS.items():
        out[f"S_{key}"] = score(out[ind.column], ind, rescale_optimum)
    out["SQI"] = out[[f"S_{k}" for k in INDICATORS]].mean(axis=1)
    out["LDI"] = 1 - out["SQI"]
    out["Class"] = [CLASSES[i] for i in classify(out["LDI"])]
    return out


def classify(ldi):
    """0 = Not, 1 = Moderately, 2 = Highly Degraded. A value equal to a break stays in the lower class."""
    return np.digitize(np.asarray(ldi, float), BREAKS, right=True)


# ---------------------------------------------------------------- input
def load_points(path) -> gpd.GeoDataFrame:
    path = Path(path)
    df = pd.read_excel(path) if path.suffix.lower() in (".xlsx", ".xls") else pd.read_csv(path)
    need = ["Sample ID", "LGA", "Longitude", "Latitude"] + [i.column for i in INDICATORS.values()]
    missing = [c for c in need if c not in df.columns]
    if missing:
        raise ValueError(f"Missing columns: {missing}")
    if df[need].isna().any().any():
        raise ValueError("Blank cells found in required columns; fix or drop those rows first")
    if df["Sample ID"].duplicated().any():
        raise ValueError(f"Duplicate sample IDs: {df.loc[df['Sample ID'].duplicated(), 'Sample ID'].tolist()}")
    pts = gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df.Longitude, df.Latitude), crs=CRS_GEO)
    return pts.to_crs(CRS_METRIC)


# ---------------------------------------------------------------- interpolation
def idw(xy, values, targets, power=2.0, k=12, skip_self=False):
    """Inverse distance weighting from the k nearest points. skip_self gives leave-one-out estimates."""
    values = np.asarray(values, float)
    k = min(k, len(values) - int(skip_self))
    dist, idx = cKDTree(xy).query(targets, k=k + int(skip_self))
    dist, idx = np.atleast_2d(dist.T).T, np.atleast_2d(idx.T).T
    if skip_self:
        dist, idx = dist[:, 1:], idx[:, 1:]
    weight = 1.0 / np.maximum(dist, 1e-6) ** power     # a target on a sample takes that sample's value
    return (weight * values[idx]).sum(1) / weight.sum(1)


def make_grid(pts, cell=1000.0, buffer=10_000.0):
    """Cell centres covering the convex hull of the points plus a buffer. No prediction beyond that."""
    area = pts.union_all().convex_hull.buffer(buffer)
    x0, y0, x1, y1 = area.bounds
    nx, ny = int(np.ceil((x1 - x0) / cell)), int(np.ceil((y1 - y0) / cell))
    transform = from_origin(x0, y1, cell, cell)
    gx, gy = np.meshgrid(x0 + (np.arange(nx) + .5) * cell, y1 - (np.arange(ny) + .5) * cell)
    inside = geometry_mask([area], (ny, nx), transform, invert=True)
    return gx, gy, inside, transform


def cross_validate(xy, values, powers=(1, 1.5, 2, 3), ks=(6, 12, 24)):
    """Leave-one-out error for each setting. skill = 1 - MSE / MSE(predicting the mean of the others).

    skill <= 0 means the map predicts an unsampled location no better than the overall mean does.
    """
    v = np.asarray(values, float)
    base = (v.sum() - v) / (len(v) - 1)
    mse0 = np.mean((base - v) ** 2)
    rows = []
    for p in powers:
        for k in ks:
            e = idw(xy, v, xy, p, k, skip_self=True) - v
            rows.append(dict(power=p, k=k, bias=e.mean(), mae=np.abs(e).mean(),
                             rmse=np.sqrt(np.mean(e ** 2)), skill=1 - np.mean(e ** 2) / mse0))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- output
def write_tif(path, arr, transform, dtype="float32", nodata=-9999):
    with rasterio.open(path, "w", driver="GTiff", height=arr.shape[0], width=arr.shape[1], count=1,
                       dtype=dtype, crs=CRS_METRIC, transform=transform, nodata=nodata,
                       compress="deflate") as dst:
        dst.write(arr.astype(dtype), 1)


def draw_map(path, hazard, pts, transform, title, note):
    cls = np.ma.masked_invalid(np.where(np.isnan(hazard), np.nan, classify(np.nan_to_num(hazard))))
    h, w = hazard.shape
    cell, left, top = transform.a, transform.c, transform.f
    fig, ax = plt.subplots(figsize=(9, 6.2), dpi=150)
    ax.imshow(cls, extent=(left, left + w * cell, top - h * cell, top), cmap=ListedColormap(COLOURS),
              vmin=-.5, vmax=2.5, interpolation="nearest")
    ax.scatter(pts.geometry.x, pts.geometry.y, s=9, c="black", linewidths=0)
    ax.plot([left, left + 50_000], [top - h * cell - 8_000] * 2, "k-", lw=3)
    ax.text(left + 25_000, top - h * cell - 12_000, "50 km", ha="center", va="top", fontsize=9)
    ax.set_ylim(top - h * cell - 30_000, top + 4_000)
    ax.set_axis_off()
    ax.set_title(title, loc="left", fontsize=13, weight="bold")
    handles = [Patch(color=c, label=l) for c, l in zip(COLOURS, CLASSES)]
    handles.append(plt.Line2D([], [], marker="o", ls="", c="black", ms=3, label="Sample point"))
    ax.legend(handles=handles, loc="lower right", frameon=False, fontsize=9)
    fig.text(.02, .015, note, fontsize=7.5, color="#444")
    fig.tight_layout(rect=(0, .03, 1, 1))
    fig.savefig(path)
    plt.close(fig)


def run(points, out="outputs", power=2.0, k=12, cell=1000.0, rescale_optimum=False, label="") -> dict:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    pts = load_points(points)
    pts = gpd.GeoDataFrame(add_ldi(pts, rescale_optimum), geometry="geometry", crs=CRS_METRIC)
    xy = np.c_[pts.geometry.x, pts.geometry.y]
    gx, gy, inside, transform = make_grid(pts, cell)
    targets = np.c_[gx[inside], gy[inside]]
    note = f"{label} IDW power {power:g}, {k} nearest points, {cell:g} m cells, UTM 32N.".strip()

    cv = []
    # Indicators are mapped as hazard (1 - score), so every layer reads the same way as the LDI.
    layers = {key: 1 - pts[f"S_{key}"] for key in INDICATORS} | {"LDI": pts["LDI"]}
    for name, values in layers.items():
        surface = np.full(gx.shape, np.nan)
        surface[inside] = idw(xy, values, targets, power, k)
        write_tif(out / f"{name}_hazard.tif", np.nan_to_num(surface, nan=-9999), transform)
        title = "Composite Land Degradation Index" if name == "LDI" else f"{INDICATORS[name].column}: hazard"
        draw_map(out / f"{name}_hazard.png", surface, pts, transform, title, note)
        cv.append(cross_validate(xy, values).assign(layer=name))
        if name == "LDI":
            cls = np.where(np.isnan(surface), 255, classify(np.nan_to_num(surface)))
            write_tif(out / "LDI_class.tif", cls, transform, "uint8", 255)
    cv = pd.concat(cv)[["layer", "power", "k", "bias", "mae", "rmse", "skill"]]
    cv.round(4).to_csv(out / "cross_validation.csv", index=False)

    pts.drop(columns="geometry").round(4).to_csv(out / "points_scored.csv", index=False)
    lga = pts.groupby("LGA")["LDI"].agg(n="size", mean="mean", min="min", max="max").round(3)
    lga.sort_values("mean", ascending=False).to_csv(out / "ldi_by_lga.csv")
    chosen = cv[(cv.power == power) & (cv.k == k)].set_index("layer")["skill"] if k in (6, 12, 24) else {}
    summary = dict(n=len(pts), mean_LDI=round(float(pts.LDI.mean()), 3),
                   min_LDI=round(float(pts.LDI.min()), 3), max_LDI=round(float(pts.LDI.max()), 3),
                   class_counts={c: int((pts.Class == c).sum()) for c in CLASSES},
                   rescale_optimum=rescale_optimum, power=power, k=k, cell_m=cell,
                   loocv_skill={a: round(float(b), 3) for a, b in dict(chosen).items()})
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Soil degradation-hazard mapping")
    ap.add_argument("points", help="CSV or XLSX of sample points")
    ap.add_argument("--out", default="outputs")
    ap.add_argument("--power", type=float, default=2.0)
    ap.add_argument("--k", type=int, default=12, help="nearest points used per cell")
    ap.add_argument("--cell", type=float, default=1000.0, help="cell size in metres")
    ap.add_argument("--rescale-optimum", action="store_true", help="let pH score 1.0 at its optimum")
    ap.add_argument("--label", default="", help="text printed at the start of each map note")
    print(json.dumps(run(**vars(ap.parse_args())), indent=2))
