import math

from astropy import units as u
from astropy.coordinates import Angle


# CONVERSIÓN DE COORDENADAS ASTRONÓMICAS

def parse_ra(value):
    """Convierte la ascensión recta de h:m:s a grados."""
    if not isinstance(value, str):
        raise ValueError("Introduce la RA en formato HH:MM:SS.")

    angle = Angle(value, unit=u.hourangle)

    if not 0 <= angle.hour < 24:
        raise ValueError("La RA debe estar entre 0 y 24 horas.")

    return float(angle.degree)


def parse_dec(value):
    """Convierte la declinación de grados, minutos y segundos"""
    angle = Angle(value, unit=u.deg)

    if not -90 <= angle.degree <= 90:
        raise ValueError("La declinación debe estar entre -90° y +90°")

    return float(angle.degree)


def format_ra(ra_deg):
    """Expresa la ascensión recta en horas, minutos y segundos"""
    return Angle(ra_deg % 360, unit=u.deg).to_string(
        unit=u.hourangle,
        sep=("h ", "m ", "s"),
        precision=2,
        pad=True
    )


def format_dec(dec_deg):
    """Expresa la declinación en grados, minutos y segundos."""
    return Angle(dec_deg, unit=u.deg).to_string(
        unit=u.deg,
        sep=("° ", "′ ", "″"),
        precision=2,
        pad=True,
        alwayssign=True
    )


# CONFIGURACIÓN ÓPTICA DEL TELESCOPIO

def calculate_optics(
    aperture_mm,
    focal_length_mm,
    eyepiece_mm,
    apparent_fov_deg,
    wavelength_nm=550.0
):
    """Calcula las propiedades ópticas de un telescopio ideal."""

    values = (
        aperture_mm,
        focal_length_mm,
        eyepiece_mm,
        apparent_fov_deg,
        wavelength_nm
    )

    if any(not math.isfinite(v) or v <= 0 for v in values):
        raise ValueError("Los parámetros ópticos deben ser positivos y finitos.")

    if apparent_fov_deg >= 180:
        raise ValueError("El campo aparente debe ser menor que 180°.")

    # Aumentos
    magnification = focal_length_mm / eyepiece_mm

    # Relación focal
    focal_ratio = focal_length_mm / aperture_mm

    # Campo de visión real aproximado
    true_fov_deg = apparent_fov_deg / magnification

    # Radio angular para consultar Gaia DR3
    field_radius_deg = true_fov_deg / 2

    # Pupila de salida
    exit_pupil_mm = aperture_mm / magnification

    # Resolución angular: criterio de Rayleigh
    wavelength_m = wavelength_nm * 1e-9
    aperture_m = aperture_mm * 1e-3

    resolution_rad = 1.22 * wavelength_m / aperture_m
    resolution_arcsec = math.degrees(resolution_rad) * 3600

    return {
        "magnification": magnification,
        "focal_ratio": focal_ratio,
        "true_fov_deg": true_fov_deg,
        "field_radius_deg": field_radius_deg,
        "exit_pupil_mm": exit_pupil_mm,
        "resolution_arcsec": resolution_arcsec
    }