import numpy as np
import polars as pl
import pytest

from stay_demand_forecasting.calibration import ConformalIntervals, RemainingScaleCalibrator


def _rows(n_folds: int = 4, n: int = 4000, under: float = 0.9, seed: int = 0) -> pl.DataFrame:
    """Synthetic backtest rows where the model systematically forecasts ``under`` × the true remaining."""
    rng = np.random.default_rng(seed)
    frames = []
    for f in range(n_folds):
        obs = rng.uniform(0, 100, n)
        remaining = rng.gamma(2.0, 50.0, n)
        noise = rng.normal(1.0, 0.15, n)
        frames.append(
            pl.DataFrame(
                {
                    "fold": [f"F{f}"] * n,
                    "h": rng.integers(1, 31, n),
                    "base": rng.uniform(1, 3000, n),
                    "obs": obs,
                    "y": obs + remaining * noise,
                    "y_hat": obs + under * remaining,
                }
            )
        )
    return pl.concat(frames)


def test_scale_calibrator_recovers_systematic_under_forecast() -> None:
    cal = RemainingScaleCalibrator().fit(_rows(under=0.9))
    assert cal.factor == pytest.approx(1 / 0.9, abs=0.05)
    out = cal.apply(np.array([10.0]), np.array([19.0]))
    assert out[0] == pytest.approx(10 + cal.factor * 9)


def test_conformal_band_has_nominal_coverage_out_of_fold() -> None:
    rows = _rows()
    band = ConformalIntervals(0.1, 0.9).fit(rows, evaluate=["F0", "F1"])
    for report in band.report:
        assert 0.72 <= report["coverage_cells"] <= 0.88
    lo, hi = band.band(*(rows[c].to_numpy().astype(float) for c in ("h", "base", "obs", "y_hat")))
    assert np.all(lo >= rows["obs"].to_numpy() - 1e-9)
    assert np.all(hi >= rows["y_hat"].to_numpy() - 1e-9)
