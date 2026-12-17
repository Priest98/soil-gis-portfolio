"""Download the open inputs into data/ (about 1.7 GB). Files already present are skipped."""
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

D = Path(__file__).with_name("data")
GB = "https://media.githubusercontent.com/media/wmgeolab/geoBoundaries/main/releaseData/gbOpen/NGA"
JRC = "https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/CEMS-GLOFAS/flood_hazard"
CHIRPS = "https://data.chc.ucsb.edu/products/CHIRPS/v3.0/monthly/africa/tifs"
DEM = "https://copernicus-dem-30m.s3.amazonaws.com"
LONLAT = "http://www.opengis.net/def/crs/EPSG/0/4326"

jobs = {f"adm{i}.geojson": f"{GB}/ADM{i}/geoBoundaries-NGA-ADM{i}.geojson" for i in (1, 2)}
for tile in ("ID117_N20_W0", "ID118_N10_W0"):
    jobs[f"flood/{tile}_RP100_depth.tif"] = f"{JRC}/RP100/{tile}_RP100_depth.tif"
    jobs[f"flood/{tile}_permanent_water.tif"] = f"{JRC}/Permanent_WaterBodies/{tile}_permanent_water.tif"
for y in range(2016, 2026):
    for m in range(1, 13):
        jobs[f"chirps/chirps-v3.0.{y}.{m:02d}.tif"] = f"{CHIRPS}/chirps-v3.0.{y}.{m:02d}.tif"
for la in range(7, 12):
    for lo in range(3, 8):
        n = f"Copernicus_DSM_COG_10_N{la:02d}_00_E{lo:03d}_00_DEM"
        jobs[f"dem/{n}.tif"] = f"{DEM}/{n}/{n}.tif"
for v in ("phh2o", "soc", "sand", "silt", "clay"):
    q = [("map", f"/map/{v}.map"), ("SERVICE", "WCS"), ("VERSION", "2.0.1"), ("REQUEST", "GetCoverage"),
         ("COVERAGEID", f"{v}_0-5cm_mean"), ("FORMAT", "image/tiff"), ("SUBSET", "long(3.4,7.7)"),
         ("SUBSET", "lat(7.9,11.6)"), ("SUBSETTINGCRS", LONLAT), ("OUTPUTCRS", LONLAT)]
    jobs[f"soil/{v}.tif"] = "https://maps.isric.org/mapserv?" + urllib.parse.urlencode(q)


def get(item):
    path, url = D / item[0], item[1]
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(4):
        try:
            r = requests.get(url, timeout=300)
            r.raise_for_status()
            part = path.with_suffix(".part")
            part.write_bytes(r.content)
            part.rename(path)
            return print("ok", item[0])
        except requests.RequestException as e:
            err = e
    raise SystemExit(f"Failed: {url}\n{err}")


if __name__ == "__main__":
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(get, jobs.items()))
