import pytest

from mount import (
    SIDEREAL_RATE,
    validate_mount,
    equatorial_trajectory,
    check_equatorial_path,
    sidereal_tracking,
)


# RESTRICCIONES INSTRUMENTALES

def test_allowed_target():
    assert validate_mount(
        {"alt_deg": 45, "ha_h": -2}, 24.12
    ) == []


@pytest.mark.parametrize("alt", [-10, 5, 86])
def test_altitude_limits(alt):
    assert validate_mount(
        {"alt_deg": alt, "ha_h": 0}, 24.12
    )


@pytest.mark.parametrize("ha", [-5, 5])
def test_hour_angle_limits(ha):
    assert validate_mount(
        {"alt_deg": 45, "ha_h": ha}, 24.12
    )


@pytest.mark.parametrize("ha", [-4, 4])
def test_hour_angle_boundary(ha):
    assert validate_mount(
        {"alt_deg": 45, "ha_h": ha}, 24.12
    ) == []


def test_custom_hour_angle_limit():
    assert validate_mount(
        {"alt_deg": 45, "ha_h": 3},
        24.12,
        max_ha=2
    )


def test_declination_limits():
    assert validate_mount(
        {"alt_deg": 45, "ha_h": 0},
        60,
        min_dec=-45,
        max_dec=45
    )


@pytest.mark.parametrize("limits", [
    {"min_alt": 80, "max_alt": 20},
    {"max_ha": 0},
    {"max_ha": 13},
    {"min_dec": 45, "max_dec": -45},
])
def test_invalid_limits(limits):
    with pytest.raises(ValueError):
        validate_mount(
            {"alt_deg": 45, "ha_h": 0},
            24.12,
            **limits
        )


# TRAYECTORIA ECUATORIAL

def test_trajectory_samples():
    path = equatorial_trajectory(
        -1.67, -2, 0, -2.58, 24.12, n=101
    )
    assert len(path) == 101


def test_trajectory_endpoints():
    path = equatorial_trajectory(
        -1.67, -2, 0, -2.58, 24.12
    )

    assert path.iloc[0]["ha_h"] == pytest.approx(-2)
    assert path.iloc[0]["dec_deg"] == pytest.approx(0)

    assert path.iloc[-1]["ha_h"] == pytest.approx(-2.58)
    assert path.iloc[-1]["dec_deg"] == pytest.approx(24.12)


def test_polar_axis_angle():
    path = equatorial_trajectory(
        -1.67, -2, 0, -2.58, 24.12
    )

    assert path.iloc[-1]["polar_angle_deg"] == pytest.approx(
        -2.58 * 15
    )


def test_valid_path():
    path = equatorial_trajectory(
        -1.67, -2, 0, -2.58, 24.12
    )

    assert check_equatorial_path(path) == []


def test_blocked_path():
    path = equatorial_trajectory(
        -1.67, 0, 0, -2.58, 24.12
    )

    assert check_equatorial_path(path)


# SEGUIMIENTO SIDERAL

def test_sidereal_rate():
    assert SIDEREAL_RATE == pytest.approx(
        15.0410686, abs=0.00001
    )


def test_tracking_samples():
    track = sidereal_tracking(
        -1.67, -2.58, 24.12,
        duration_min=120,
        step_min=5
    )

    assert len(track) == 25


def test_constant_declination():
    track = sidereal_tracking(
        -1.67, -2.58, 24.12
    )

    assert (track["dec_deg"] == 24.12).all()


def test_polar_movement():
    track = sidereal_tracking(
        -1.67, -2.58, 24.12,
        duration_min=60
    )

    assert track.iloc[-1]["polar_movement_deg"] == pytest.approx(
        SIDEREAL_RATE
    )


def test_hour_angle_evolution():
    track = sidereal_tracking(
        -1.67, -2.58, 24.12,
        duration_min=60
    )

    assert track.iloc[-1]["ha_h"] == pytest.approx(
        -2.58 + SIDEREAL_RATE / 15
    )


def test_tracking_allowed():
    track = sidereal_tracking(
        -1.67, -2.58, 24.12,
        duration_min=120,
        step_min=5
    )

    assert track["allowed"].all()


def test_tracking_blocked():
    track = sidereal_tracking(
        -1.67, 3.5, 24.12,
        duration_min=60,
        step_min=5
    )

    assert not bool(track.iloc[-1]["allowed"])


def test_tracking_final_time():
    track = sidereal_tracking(
        -1.67, -2.58, 24.12,
        duration_min=62,
        step_min=5
    )

    assert track.iloc[-1]["minute"] == 62


@pytest.mark.parametrize("duration, step", [
    (-60, 5),
    (60, 0),
    (60, -5),
])
def test_invalid_tracking_time(duration, step):
    with pytest.raises(ValueError):
        sidereal_tracking(
            -1.67, -2.58, 24.12,
            duration_min=duration,
            step_min=step
        )