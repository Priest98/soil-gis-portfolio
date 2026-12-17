import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
import soilhazard as sh  # noqa: E402


def test_threshold_scores_half_and_directions_hold():
    for ind in sh.INDICATORS.values():
        assert sh.score(ind.x0, ind) == pytest.approx(0.5)
    oc, bd, ph = sh.INDICATORS["OC"], sh.INDICATORS["BD"], sh.INDICATORS["pH"]
    assert sh.score(3, oc) > sh.score(1, oc)
    assert sh.score(1.2, bd) > sh.score(1.7, bd)
    assert sh.score(6.5, ph) > max(sh.score(5, ph), sh.score(8, ph))
    assert sh.score(6.5, ph, rescale_optimum=True) == pytest.approx(1.0)


def test_zero_concentration_scores_zero():
    assert sh.score(0, sh.INDICATORS["AvP"]) == pytest.approx(0, abs=1e-9)


def test_class_breaks_belong_to_lower_class():
    assert list(sh.classify([0.33, 0.331, 0.66, 0.661])) == [0, 1, 1, 2]


def test_ldi_by_hand():
    row = {i.column: [i.x0] for i in sh.INDICATORS.values()}
    assert sh.add_ldi(pd.DataFrame(row)).LDI[0] == pytest.approx(0.5)


def test_idw_is_exact_at_samples_and_bounded():
    rng = np.random.default_rng(1)
    xy, v = rng.uniform(0, 1000, (40, 2)), rng.uniform(0, 1, 40)
    assert np.allclose(sh.idw(xy, v, xy), v)
    z = sh.idw(xy, v, rng.uniform(0, 1000, (200, 2)))
    assert z.min() >= v.min() and z.max() <= v.max()


def test_idw_two_points_by_hand():
    z = sh.idw(np.array([[0, 0], [3, 0]]), [0, 1], np.array([[1, 0]]), power=2, k=2)
    assert z[0] == pytest.approx((1 / 4) / (1 + 1 / 4))


def test_leave_one_out_never_sees_the_left_out_value():
    xy = np.array([[0, 0], [1, 0], [2, 0], [3, 0]], float)
    a = sh.idw(xy, [0, 0, 0, 0], xy, k=3, skip_self=True)
    b = sh.idw(xy, [0, 99, 0, 0], xy, k=3, skip_self=True)
    assert a[1] == b[1] == 0


def test_bad_input_is_rejected(tmp_path):
    f = Path(__file__).parents[1] / "data" / "synthetic_points.csv"
    d = pd.read_csv(f)
    pd.concat([d, d.head(1)]).to_csv(tmp_path / "dup.csv", index=False)
    with pytest.raises(ValueError, match="Duplicate"):
        sh.load_points(tmp_path / "dup.csv")
    d.drop(columns="pH H2O").to_csv(tmp_path / "col.csv", index=False)
    with pytest.raises(ValueError, match="Missing"):
        sh.load_points(tmp_path / "col.csv")
