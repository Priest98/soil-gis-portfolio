# Methods note

Sample points in, classified hazard maps out, with an error estimate for every map.
The maps in `outputs/` use **synthetic data**. They demonstrate the code and describe no real place.

## 1. Scoring

Each indicator is scored from 0 (worst) to 1 (best) with S = 1 / (1 + (x / x0)^b).
The steepness b is -2.5 where more is better and +2.5 where less is better.

| Indicator | Threshold x0 | Direction |
|---|---|---|
| pH in water | 6.5 | Optimum |
| Organic carbon (%) | 2.0 | More is better |
| Total nitrogen (%) | 0.15 | More is better |
| Available phosphorus (mg/kg) | 10 | More is better |
| Bulk density (g/cm³) | 1.6 | Less is better |
| Aggregate stability (%) | 40 | More is better |

The Soil Quality Index (SQI) is the equal-weight mean of the six scores, and LDI = 1 - SQI.
Classes are Not Degraded (up to 0.33), Moderately Degraded (up to 0.66) and Highly Degraded (above 0.66).

**The pH ceiling.** The curve equals 0.5 at x0. For pH, x0 is the best possible value, so pH can never score above 0.5
and every LDI is pushed up by as much as 0.08. `--rescale-optimum` doubles the pH score so that the optimum scores 1.0.
The default keeps the original form. Report which one was used, because class counts are sensitive to it.

## 2. Interpolation

| Setting | Default | Reason |
|---|---|---|
| Projection | UTM zone 32N | Distances must be in metres. Scale error reaches about 0.3% at 4.6° E, which is negligible here. |
| Power | 2 | The usual IDW default. Compare alternatives in `cross_validation.csv`. |
| Neighbours | 12 nearest | Adapts to uneven sampling, where a fixed radius can find no points. |
| Cell size | 1 km | Fine enough to draw, and far finer than typical sample spacing. It adds no information. |
| Extent | Convex hull + 10 km | Avoids predicting far outside the sampled area. |

Indicators are scored first and then interpolated, so all seven layers share one 0-1 hazard scale.

## 3. Validation

Leave-one-out cross-validation removes each point, predicts it from the rest, and records the error.
`skill` compares that error with simply predicting the mean. A skill of 1 is perfect. **At 0 or below, the map
predicts unsampled places no better than the overall mean**, and its patterns should not be read between sample points.

The demo data were generated with spatial structure, so skill is high here. Real soil data often score much lower.

## 4. Limits

- IDW gives no uncertainty for individual cells. Kriging would, if a variogram shows spatial structure.
- Equal weights are a choice. No weighting has been tested against crop yield.
- If one indicator is estimated from another, such as bulk density from carbon, the index counts the same information twice.
