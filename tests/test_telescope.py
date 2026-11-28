import pytest

from telescope import (
    parse_ra,
    parse_dec,
    format_ra,
    format_dec,
    calculate_optics,
)


# CONVERSIONES ASTRONÓMICAS

@pytest.mark.parametrize("value, expected", [
    ("00:00:00", 0.0),
    ("06:00:00", 90.0),
    ("12:00:00", 180.0),
    ("18:00:00", 270.0),
    ("03:47:00", 56.75),
])
def test_parse_ra(value, expected):
    assert parse_ra(value) == pytest.approx(expected)


@pytest.mark.parametrize("value, expected", [
    ("+24:07:12", 24.12),
    ("-24:07:12", -24.12),
    ("-00:30:00", -0.5),
    ("+90:00:00", 90.0),
    ("-90:00:00", -90.0),
])
def test_parse_dec(value, expected):
    assert parse_dec(value) == pytest.approx(expected)


def test_format_ra():
    assert format_ra(56.75) == "03h 47m 00.00s"


def test_format_dec():
    assert format_dec(-24.12) == "-24° 07′ 12.00″"


def test_invalid_ra():
    with pytest.raises(ValueError):
        parse_ra("25:00:00")


def test_invalid_dec():
    with pytest.raises(ValueError):
        parse_dec("+95:00:00")


# PROPIEDADES ÓPTICAS

def test_magnification():
    optics = calculate_optics(150, 1000, 25, 50)
    assert optics["magnification"] == pytest.approx(40.0)


def test_focal_ratio():
    optics = calculate_optics(150, 1000, 25, 50)
    assert optics["focal_ratio"] == pytest.approx(1000 / 150)


def test_field_of_view():
    optics = calculate_optics(150, 1000, 25, 50)
    assert optics["true_fov_deg"] == pytest.approx(1.25)


def test_gaia_radius():
    optics = calculate_optics(150, 1000, 25, 50)
    assert optics["field_radius_deg"] == pytest.approx(0.625)


def test_exit_pupil():
    optics = calculate_optics(150, 1000, 25, 50)
    assert optics["exit_pupil_mm"] == pytest.approx(3.75)


def test_rayleigh_resolution():
    optics = calculate_optics(150, 1000, 25, 50)
    assert optics["resolution_arcsec"] == pytest.approx(
        0.92269, abs=0.00001
    )


def test_increasing_focal_length():
    first = calculate_optics(150, 1000, 25, 50)
    second = calculate_optics(150, 2000, 25, 50)

    assert second["magnification"] > first["magnification"]
    assert second["true_fov_deg"] < first["true_fov_deg"]


def test_increasing_aperture():
    first = calculate_optics(100, 1000, 25, 50)
    second = calculate_optics(200, 1000, 25, 50)

    assert second["resolution_arcsec"] < first["resolution_arcsec"]


# VALIDACIÓN DE ENTRADAS INCORRECTAS

@pytest.mark.parametrize("parameters", [
    (0, 1000, 25, 50),
    (-150, 1000, 25, 50),
    (150, 0, 25, 50),
    (150, 1000, 0, 50),
    (150, 1000, 25, 0),
    (150, 1000, 25, 180),
    (float("nan"), 1000, 25, 50),
    (150, float("inf"), 25, 50),
])
def test_invalid_optics(parameters):
    with pytest.raises(ValueError):
        calculate_optics(*parameters)