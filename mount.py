import numpy as np
import pandas as pd

from astro import ideal_altaz


# CONSTANTES

SIDEREAL_DAY_H = 23.9344696
SIDEREAL_RATE = 360.0 / SIDEREAL_DAY_H


# RESTRICCIONES DEL TELESCOPIO

def validate_mount(
    result,
    dec_deg,
    min_alt=10.0,
    max_alt=85.0,
    max_ha=4.0,
    min_dec=-90.0,
    max_dec=90.0
):
    """Valida las restricciones de una montura ecuatorial idealizada"""

    if not 0 <= min_alt < max_alt <= 90:
        raise ValueError("Límites de altitud inválidos")

    if not 0 < max_ha <= 12:
        raise ValueError("Límite de ángulo horario inválido")

    if not -90 <= min_dec < max_dec <= 90:
        raise ValueError("Límites de declinación inválidos")

    alt = float(result["alt_deg"])
    ha = float(result["ha_h"])

    if not np.isfinite([alt, ha, dec_deg]).all():
        raise ValueError("Las coordenadas deben ser finitas")

    if not -90 <= dec_deg <= 90:
        raise ValueError("Declinación inválida")

    errors = []

    if alt < 0:
        errors.append(
            "El objetivo está debajo del horizonte"
        )

    elif alt < min_alt:
        errors.append(
            f"Altitud inferior al límite de {min_alt}°"
        )

    if alt > max_alt:
        errors.append(
            f"Altitud superior al límite de {max_alt}°"
        )

    if abs(ha) > max_ha:
        errors.append(
            f"Ángulo horario fuera del intervalo ±{max_ha} h"
        )

    if not min_dec <= dec_deg <= max_dec:
        errors.append(
            "Declinación fuera de los límites del instrumento"
        )

    return errors


# TRAYECTORIA DE APUNTAMIENTO ECUATORIAL

def equatorial_trajectory(
    latitude_deg,
    start_ha_h,
    start_dec_deg,
    target_ha_h,
    target_dec_deg,
    n=101
):
    """
    Simula el movimiento de los ejes de una montura ecuatorial durante el apuntamiento

    Se considera un instante sidéreo fijo
    """

    if not -90 <= latitude_deg <= 90:
        raise ValueError("Latitud inválida")

    if not -12 <= start_ha_h <= 12:
        raise ValueError("Ángulo horario inicial inválido")

    if not -12 <= target_ha_h <= 12:
        raise ValueError("Ángulo horario final inválido")

    if not -90 <= start_dec_deg <= 90:
        raise ValueError("Declinación inicial inválida")

    if not -90 <= target_dec_deg <= 90:
        raise ValueError("Declinación final inválida")

    if not isinstance(n, int) or n < 2:
        raise ValueError("Se requieren al menos dos puntos")

    hour_angles = np.linspace(
        start_ha_h,
        target_ha_h,
        n
    )

    declinations = np.linspace(
        start_dec_deg,
        target_dec_deg,
        n
    )

    points = []

    for i, (ha, dec) in enumerate(
        zip(hour_angles, declinations)
    ):

        alt, az = ideal_altaz(
            latitude_deg,
            float(dec),
            float(ha)
        )

        points.append({
            "progress": 100 * i / (n - 1),
            "ha_h": float(ha),
            "polar_angle_deg": float(ha * 15),
            "dec_deg": float(dec),
            "alt_deg": alt,
            "az_deg": az
        })

    return pd.DataFrame(points)


# VALIDACIÓN DE LA TRAYECTORIA

def check_equatorial_path(
    path,
    min_alt=10.0,
    max_alt=85.0,
    max_ha=4.0,
    min_dec=-90.0,
    max_dec=90.0
):
    """Comprueba las restricciones en cada punto de la trayectoria"""

    errors = []

    for index, point in path.iterrows():

        point_errors = validate_mount(
            point,
            point["dec_deg"],
            min_alt,
            max_alt,
            max_ha,
            min_dec,
            max_dec
        )

        if point_errors:
            errors.append({
                "point": index,
                "progress": point["progress"],
                "reason": "; ".join(point_errors)
            })

    return errors


# SEGUIMIENTO SIDERAL

def sidereal_tracking(
    latitude_deg,
    initial_ha_h,
    dec_deg,
    duration_min=120,
    step_min=5,
    min_alt=10.0,
    max_alt=85.0,
    max_ha=4.0,
    min_dec=-90.0,
    max_dec=90.0
):
    """
    Simula el seguimiento de una estrella fija mediante
    el movimiento uniforme del eje polar.

    La declinación permanece constante.
    """

    if not -90 <= latitude_deg <= 90:
        raise ValueError("Latitud inválida")

    if not -12 <= initial_ha_h <= 12:
        raise ValueError("Ángulo horario inicial inválido")

    if not -90 <= dec_deg <= 90:
        raise ValueError("Declinación inválida")

    if not np.isfinite(duration_min) or duration_min < 0:
        raise ValueError("Duración inválida")

    if not np.isfinite(step_min) or step_min <= 0:
        raise ValueError("El paso temporal debe ser positivo")

    times = np.arange(0, duration_min, step_min)
    times = np.append(times, duration_min)

    points = []

    for minute in times:

        elapsed_hours = minute / 60.0

        polar_movement = SIDEREAL_RATE * elapsed_hours

        ha = initial_ha_h + polar_movement / 15.0

        ha = (ha + 12) % 24 - 12

        alt, az = ideal_altaz(
            latitude_deg,
            dec_deg,
            ha
        )

        result = {
            "alt_deg": alt,
            "az_deg": az,
            "ha_h": ha
        }

        errors = validate_mount(
            result,
            dec_deg,
            min_alt,
            max_alt,
            max_ha,
            min_dec,
            max_dec
        )

        points.append({
            "minute": float(minute),
            "ha_h": float(ha),
            "dec_deg": float(dec_deg),
            "alt_deg": alt,
            "az_deg": az,
            "polar_movement_deg": float(polar_movement),
            "allowed": not errors,
            "reason": "; ".join(errors)
        })

    return pd.DataFrame(points)