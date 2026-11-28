from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

from motion import check_path, track_target, trajectory
from plots import project, star_field


def test_wrap():
    p = trajectory(30, 350, 40, 10, n=101)
    assert p.az_deg.iloc[0] == 350
    assert p.az_deg.iloc[-1] == 10
    assert p.az_deg.iloc[50] == pytest.approx(0)
    assert not check_path(p, 10, 85)


def test_wrap_reverse():
    p = trajectory(40, 10, 30, 350, n=101)
    assert p.az_deg.iloc[0] == 10
    assert p.az_deg.iloc[-1] == 350
    assert p.az_deg.iloc[50] == pytest.approx(0)


def test_bad_path():
    p = trajectory(5, 10, 40, 20)
    assert check_path(p, 10, 85)


def test_path_above_max_alt():
    p = trajectory(30, 10, 89, 20)
    assert check_path(p, 10, 85)


@pytest.mark.parametrize(
    "args, kwargs",
    [
        ((30, 0, 40, 10), {"n": 1}),
        ((np.nan, 0, 40, 10), {}),
        ((95, 0, 40, 10), {}),
    ],
)
def test_invalid_trajectory_inputs(args, kwargs):
    with pytest.raises(ValueError):
        trajectory(*args, **kwargs)


def test_project_center():
    df = pd.DataFrame(
        {
            "source_id": ["CENTER"],
            "ra": [56.75],
            "dec": [24.12],
            "phot_g_mean_mag": [8.0],
            "bp_rp": [0.5],
        }
    )
    out = project(df, 56.75, 24.12, 1.0)
    assert len(out) == 1
    assert out["x"].iloc[0] == pytest.approx(0.0, abs=1e-12)
    assert out["y"].iloc[0] == pytest.approx(0.0, abs=1e-12)


def test_empty_star_field():
    empty = pd.DataFrame(
        columns=["source_id", "ra", "dec", "phot_g_mean_mag", "bp_rp"]
    )
    out = project(empty, 56.75, 24.12, 1.0)
    assert out.empty
    assert {"x", "y"}.issubset(out.columns)
    fig = star_field(empty, 56.75, 24.12, 1.0)
    assert fig is not None


def test_track_target():
    t0 = datetime(2026, 11, 28, 2, 0, tzinfo=timezone.utc)

    def fake_calc(lat, lon, h, t, ra, dec):
        dt_h = (t - t0).total_seconds() / 3600.0
        return {
            "alt_deg": 40.0 - 10.0 * dt_h,
            "az_deg": 250.0,
            "ha_h": 3.5 + dt_h,
            "lst_h": 6.0,
        }

    def fake_val(res, mn, mx, mh=4.0):
        return ["H excede 4 h"] if abs(res["ha_h"]) > mh else []

    track = track_target(
        -1.67,
        -78.65,
        2750,
        t0,
        56.75,
        24.12,
        10,
        85,
        duration_min=60,
        step_min=15,
        calc_fn=fake_calc,
        val_fn=fake_val,
    )
    assert {"time", "alt_deg", "az_deg", "ha_h", "allowed"}.issubset(track.columns)
    assert track["allowed"].tolist() == [True, True, True, False, False]

def test_star_field_bprp_and_nan():
    df = pd.DataFrame(
        {
            "source_id": ["AZUL", "ROJA", "SIN_COLOR"],
            "ra": [56.75, 57.00, 56.50],
            "dec": [24.12, 24.30, 23.95],
            "phot_g_mean_mag": [6.0, 9.0, 11.0],
            "bp_rp": [-0.1, 2.4, np.nan],
        }
    )
    fig = star_field(df, 56.75, 24.12, 1.0, mag_limit=15)
    assert len(fig.data) == 2