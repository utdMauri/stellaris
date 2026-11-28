"""Pruebas unitarias, geométricas y de integración del motor A."""

from datetime import date, datetime, time, timezone
import pytest
from astropy import units as u
from astropy.coordinates import EarthLocation, HADec, SkyCoord
from astropy.time import Time

from astro import calculate, ideal_altaz, local_to_utc, validate

UTC = datetime(2026, 11, 28, 2, tzinfo=timezone.utc)


@pytest.mark.parametrize("alt,ha,allowed", [
    (45, 0, True),
    (-5, 0, False),
    (5, 0, False),
    (10, 0, True),
    (85, 0, True),
    (85.01, 0, False),
    (45, 4, True),
    (45, -4, True),
    (45, 4.0001, False),
    (45, -4.0001, False),
])
def test_limits(alt, ha, allowed):
    result = {"alt_deg": alt, "ha_h": ha}
    assert (not validate(result, 10, 85)) == allowed


def test_multiple_reasons():
    errors = validate({"alt_deg": -20, "ha_h": -5}, 10, 85)
    assert len(errors) == 2
    assert "horizonte" in errors[0].lower()
    assert "horario" in errors[1].lower()


@pytest.mark.parametrize("lower,upper,ha_limit", [
    (-5, 85, 4), (85, 10, 4), (10, 91, 4), (10, 85, 5),
])
def test_invalid_limits(lower, upper, ha_limit):
    with pytest.raises(ValueError):
        validate({"alt_deg": 45, "ha_h": 0}, lower, upper, ha_limit)


def test_bad_result():
    with pytest.raises(ValueError):
        validate({"alt_deg": float("nan"), "ha_h": 0}, 10, 85)
    with pytest.raises(ValueError):
        validate({"ha_h": 0}, 10, 85)


def test_time_zone_and_day_rollover():
    assert local_to_utc(date(2026, 11, 27), time(21), "America/Guayaquil") == UTC


def test_bad_zone():
    with pytest.raises(ValueError):
        local_to_utc(date(2026, 11, 27), time(21), "Zona/NoExiste")


@pytest.mark.parametrize("day,hour", [
    (date(2026, 3, 8), time(2, 30)),   # Hora inexistente.
    (date(2026, 11, 1), time(1, 30)),  # Hora ambigua.
])
def test_dst_ambiguity(day, hour):
    with pytest.raises(ValueError):
        local_to_utc(day, hour, "America/New_York")


@pytest.mark.parametrize("ha,alt_expected,az_expected", [
    (0, 90, None),
    (-6, 0, 90),
    (6, 0, 270),
    (12, -90, None),
])
def test_analytic_equator(ha, alt_expected, az_expected):
    alt, az = ideal_altaz(0, 0, ha)
    assert alt == pytest.approx(alt_expected, abs=1e-7)
    if az_expected is None:
        assert az is None
    else:
        assert az == pytest.approx(az_expected, abs=1e-7)


@pytest.mark.parametrize("lat,lon,ra,dec", [
    (91, -78.65, 56.75, 24.12),
    (-1.67, -181, 56.75, 24.12),
    (-1.67, -78.65, -1, 24.12),
    (-1.67, -78.65, 56.75, 91),
    (-1.67, -78.65, float("inf"), 24.12),
])
def test_bad_coordinates(lat, lon, ra, dec):
    with pytest.raises(ValueError):
        calculate(lat, lon, 2750, UTC, ra, dec)


def test_reject_naive_time():
    with pytest.raises(ValueError):
        calculate(-1.67, -78.65, 2750, UTC.replace(tzinfo=None), 56.75, 24.12)


def test_ra_wrap():
    a = calculate(-1.67, -78.65, 2750, UTC, 0, 10)
    b = calculate(-1.67, -78.65, 2750, UTC, 360, 10)
    assert a == pytest.approx(b, abs=1e-9)


@pytest.mark.parametrize("ha,dec", [(-3, 20), (3, -10), (7, 20)])
def test_topocentric_geometry(ha, dec):
    # Construir un objetivo de ángulo horario y decl. conocidos y transformar
    # a ICRS. Comprobar que calculate recupera H y la geometría analítica.
    lat, lon, height = -1.67, -78.65, 2750
    loc = EarthLocation.from_geodetic(lon*u.deg, lat*u.deg, height*u.m)
    known = SkyCoord(HADec(
        ha=ha*u.hourangle, dec=dec*u.deg, obstime=Time(UTC),
        location=loc, pressure=0*u.hPa,
    )).icrs
    result = calculate(lat, lon, height, UTC, known.ra.deg, known.dec.deg)
    alt, az = ideal_altaz(lat, dec, ha)
    assert result["ha_h"] == pytest.approx(ha, abs=1e-5)
    assert result["alt_deg"] == pytest.approx(alt, abs=1e-4)
    delta_az = (result["az_deg"] - az + 180) % 360 - 180
    assert abs(delta_az) < 1e-4


def test_real_field_direction():
    result = calculate(-1.67, -78.65, 2750, UTC, 56.75, 24.12)
    assert set(result) == {"alt_deg", "az_deg", "ha_h", "lst_h"}
    assert -90 <= result["alt_deg"] <= 90
    assert 0 <= result["az_deg"] < 360
    assert -12 <= result["ha_h"] < 12
    assert 0 <= result["lst_h"] < 24
    assert not validate(result, 10, 85)


@pytest.mark.parametrize("day,hour,lower,expected,reason", [
    (date(2026, 11, 27), time(21), 10, True, ""),
    (date(2026, 11, 27), time(14), 10, False, "horizonte"),
    (date(2026, 11, 28), time(4), 10, False, "horario"),
    (date(2026, 11, 27), time(21), 50, False, "instrumental"),
])
def test_demonstration_cases(day, hour, lower, expected, reason):
    t = local_to_utc(day, hour, "America/Guayaquil")
    r = calculate(-1.67, -78.65, 2750, t, 56.75, 24.12)
    errors = validate(r, lower, 85)
    assert (not errors) == expected
    if reason:
        assert reason in " ".join(errors).lower()
    if reason == "horario":
        assert 10 < r["alt_deg"] < 85
        assert abs(r["ha_h"]) > 4
        assert len(errors) == 1
