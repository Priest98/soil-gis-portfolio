# Soil and water GIS portfolio

Abdulrasaq Adam Olayinka, soil scientist, Ilorin, Nigeria.

Four independent practice projects. None is client or employer work. Code was written with AI assistance (Claude).

| Project | What it shows | Data | Start with |
|---|---|---|---|
| [01 Soil hazard pipeline](01-soil-hazard-pipeline) | Python (geopandas, rasterio): scoring, IDW mapping, cross-validation | Synthetic demo points | [METHODS.md](01-soil-hazard-pipeline/METHODS.md) |
| [02 Water and soil screening](02-water-soil-screening) | Flood, rainfall, terrain and soil layers combined for Niger State | Real open data | [report.pdf](02-water-soil-screening/report.pdf) |
| [03 Field form](03-field-form) | Composite soil sampling form for Survey123, KoboToolbox or ODK | None needed | `soil_sampling_form.xlsx` |
| [04 R statistics](04-r-replication) | Descriptives, ANOVA with LSD, correlation, in R | Synthetic demo points | `report.html` |

Projects 01 and 04 follow the workflow of my M.Sc. thesis (Soil Science, University of Ilorin; submitted, award pending).
**The thesis dataset is not included, and no result shown in those two folders is a thesis result.**

## Run it

```
pip install -r requirements.txt

cd 01-soil-hazard-pipeline
python -m pytest
python soilhazard.py data/synthetic_points.csv --out outputs --label "SYNTHETIC DEMO DATA."

cd ../02-water-soil-screening
python fetch.py            # about 1.7 GB of open data
python analyse.py
python build_report.py

cd ../04-r-replication     # R with ggplot2, dplyr, tidyr, rmarkdown
Rscript test_stats.R
Rscript -e 'rmarkdown::render("report.Rmd")'
```
