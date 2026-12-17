"""Generate the demo dataset. Every value is SYNTHETIC: random fields with round-number
means chosen for illustration. Nothing here is, or is derived from, a laboratory measurement."""
from pathlib import Path
import numpy as np
import pandas as pd

rng = np.random.default_rng(2026)
n = 120
lon, lat = rng.uniform(4.8, 7.1, n), rng.uniform(8.4, 9.7, n)


def field(length=0.45):
    """Spatially correlated standard-normal values at the sample points."""
    d2 = (lon[:, None] - lon) ** 2 + (lat[:, None] - lat) ** 2
    cov = 0.7 * np.exp(-d2 / (2 * length ** 2)) + 0.3 * np.eye(n)
    return np.linalg.cholesky(cov) @ rng.standard_normal(n)


oc = np.exp(0.2 + 0.45 * field())
df = pd.DataFrame({
    "Sample ID": [f"SYN-{i:03d}" for i in range(1, n + 1)],
    "LGA": np.array(["Zone West", "Zone Central", "Zone East"])[np.digitize(lon, [5.6, 6.4])],
    "Longitude": lon.round(4), "Latitude": lat.round(4),
    "pH H2O": np.clip(5.8 + 0.5 * field(), 4.2, 7.8).round(1),
    "Org. C (%)": oc.round(2),
    "Total N (%)": (oc / 12 * np.exp(0.15 * rng.standard_normal(n))).round(3),
    "Avail. P (mg/kg)": np.exp(1.9 + 0.7 * field()).round(1),
    "BD (g/cm3)": np.clip(1.48 + 0.10 * field(), 1.15, 1.80).round(2),
    "Agg. Stab. (%)": np.clip(32 + 11 * field(), 4, 85).round(1),
})
df.to_csv(Path(__file__).with_name("synthetic_points.csv"), index=False)
