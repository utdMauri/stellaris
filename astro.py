"""
STELLARIS | Módulo A: motor astronómico para una simulación formativa.

Contrato con el resto del equipo:
    calculate(lat, lon, height_m, utc, ra_deg, dec_deg)
        -> dict(alt_deg, az_deg, ha_h, lst_h)
    validate(result, min_alt, max_alt, max_ha=4)
        -> list[str] (vacía significa permitido)

No controla instrumentos físicos. No depende de Gaia ni de VizieR.
"""

from datetime import date, datetime, time, timezone
import math
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from astropy import units as u
from astropy.coordinates import AltAz, EarthLocation, HADec, SkyCoord
from astropy.time import Time
from astropy.utils import iers

# Trabajar sin consultar servidores al transformar las coordenadas.
# Se utilizan las tablas IERS incluidas en astropy-iers-data.
# Mantener dicho paquete actualizado y prestar atención a sus advertencias.
iers.conf.auto_download = False

HOUR_ANGLE_LIMIT_H = 4.0


def _finite_number(value, name):
    """Convierte una entrada a float y rechaza NaN o infinito."""
    try:
        if isinstance(value, bool):
            raise TypeError
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} debe ser un número.") from exc
    if not math.isfinite(number):
        raise ValueError(f"{name} debe ser finito.")
    return number


def _in_range(value, name, lower, upper):
    number = _finite_number(value, name)
    if not lower <= number <= upper:
        raise ValueError(f"{name} debe estar entre {lower} y {upper}.")
    return number


def local_to_utc(day: date, clock: time, zone_name: str) -> datetime:
    """Convierte una fecha/hora local y una zona IANA en datetime UTC.

    Ejemplo: date(2026,11,27), time(21,0), "America/Guayaquil".
    Rechaza horas ambiguas o inexistentes por cambios de horario.
    """
    if not isinstance(day, date) or isinstance(day, datetime):
        raise ValueError("La fecha debe ser un objeto datetime.date.")
    if not isinstance(clock, time) or clock.tzinfo is not None:
        raise ValueError("La hora debe ser datetime.time sin zona horaria.")
    try:
        zone = ZoneInfo(zone_name)
    except (ZoneInfoNotFoundError, TypeError, ValueError) as exc:
        raise ValueError(
            f"Zona horaria desconocida: {zone_name}. Usa un nombre IANA; "
            "por ejemplo America/Guayaquil. Comprueba tzdata."
        ) from exc

    naive = datetime.combine(day, clock)
    valid_utc = set()
    for fold in (0, 1):
        local = naive.replace(tzinfo=zone, fold=fold)
        candidate = local.astimezone(timezone.utc)
        if candidate.astimezone(zone).replace(tzinfo=None) == naive:
            valid_utc.add(candidate)

    if len(valid_utc) != 1:
        raise ValueError(
            "Hora local ambigua o inexistente por cambio de horario; "
            "elige otra hora o introduce directamente UTC."
        )
    return valid_utc.pop()


def calculate(lat, lon, height_m, utc, ra_deg, dec_deg) -> dict:
    """Transforma una dirección ICRS fija a coordenadas topocéntricas.

    lat, lon: grados decimales (norte y este positivos).
    height_m: altura elipsoidal aproximada, en metros.
    utc: datetime con zona horaria (se convierte a UTC).
    ra_deg: ascensión recta ICRS en grados [0,360].
    dec_deg: declinación ICRS en grados [-90,90].

    alt_deg: altura geométrica (sin refracción).
    az_deg: azimut desde el norte, creciente hacia el este [0,360).
    ha_h: ángulo horario topocéntrico [-12,12), positivo hacia el oeste.
    lst_h: tiempo sidéreo local aparente [0,24), en horas.
    """
    lat = _in_range(lat, "Latitud (°)", -90, 90)
    lon = _in_range(lon, "Longitud (°)", -180, 180)
    height_m = _finite_number(height_m, "Altura (m)")
    ra_deg = _in_range(ra_deg, "Ascensión recta (°)", 0, 360) % 360
    dec_deg = _in_range(dec_deg, "Declinación (°)", -90, 90)
    if not isinstance(utc, datetime) or utc.utcoffset() is None:
        raise ValueError("La fecha y hora deben tener zona horaria explícita.")

    # 1. Instante de observación y posición del observador.
    t = Time(utc.astimezone(timezone.utc), scale="utc")
    location = EarthLocation.from_geodetic(
        lon=lon * u.deg,
        lat=lat * u.deg,
        height=height_m * u.m,
    )

    # 2. Dirección fija en el sistema ecuatorial de catálogo ICRS.
    target = SkyCoord(ra=ra_deg * u.deg, dec=dec_deg * u.deg, frame="icrs")

    # 3. Proyectar al sistema horizontal local, sin refracción.
    horizontal = target.transform_to(
        AltAz(obstime=t, location=location, pressure=0 * u.hPa)
    )

    # 4. Obtener H en el marco horario topocéntrico, sin mezclar RA
    # ICRS de catálogo con tiempo sidéreo aparente de la fecha.
    hourly = target.transform_to(
        HADec(obstime=t, location=location, pressure=0 * u.hPa)
    )
    lst = t.sidereal_time("apparent", longitude=location.lon)

    result = {
        "alt_deg": float(horizontal.alt.to_value(u.deg)),
        "az_deg": float(horizontal.az.to_value(u.deg) % 360),
        "ha_h": float(hourly.ha.wrap_at(12 * u.hourangle).to_value(u.hourangle)),
        "lst_h": float(lst.to_value(u.hourangle) % 24),
    }
    if not all(math.isfinite(value) for value in result.values()):
        raise ValueError("La transformación astronómica produjo valores no finitos.")
    return result


def validate(result, min_alt, max_alt, max_ha=HOUR_ANGLE_LIMIT_H) -> list[str]:
    """Aplica las restricciones del reto. No redondea antes de decidir.

    Configuración válida: 0 <= min_alt < max_alt <= 90 y 0 < max_ha <= 4.
    Si hay una configuración mal definida, lanza ValueError.
    Si el objetivo está prohibido, devuelve las causas concretas.
    """
    min_alt = _in_range(min_alt, "Altitud mínima", 0, 90)
    max_alt = _in_range(max_alt, "Altitud máxima", 0, 90)
    max_ha = _finite_number(max_ha, "Ángulo horario máximo")
    if min_alt >= max_alt:
        raise ValueError("La altitud mínima debe ser menor que la máxima.")
    if not 0 < max_ha <= HOUR_ANGLE_LIMIT_H:
        raise ValueError("El límite horario debe ser positivo y no superar 4 h.")
    try:
        alt = _in_range(result["alt_deg"], "Altitud calculada (°)", -90, 90)
        ha = _in_range(result["ha_h"], "Ángulo horario calculado (h)", -12, 12)
    except (KeyError, TypeError) as exc:
        raise ValueError("Faltan alt_deg o ha_h en el resultado.") from exc

    errors = []
    if alt < 0:
        errors.append(
            f"Objetivo bajo el horizonte geométrico: altitud {alt:.3f}°."
        )
    elif alt < min_alt:
        errors.append(
            f"Altitud {alt:.3f}° inferior al límite instrumental de {min_alt:g}°."
        )
    if alt > max_alt:
        errors.append(
            f"Altitud {alt:.3f}° superior al límite instrumental de {max_alt:g}°."
        )
    if abs(ha) > max_ha:
        errors.append(
            f"Ángulo horario {ha:+.4f} h fuera del intervalo ±{max_ha:g} h."
        )
    return errors


def ideal_altaz(lat_deg, dec_deg, ha_h) -> tuple[float, float | None]:
    """Fórmulas analíticas para comprobar la geometría esférica.

    Entrada: latitud, declinación y H del mismo sistema horario ideal.
    No sustituye calculate: no incluye modelos temporales ni de precesión.
    Devuelve (altitud en °, azimut en ° o None si no está definido).
    """
    lat = math.radians(_in_range(lat_deg, "Latitud", -90, 90))
    dec = math.radians(_in_range(dec_deg, "Declinación", -90, 90))
    ha = math.radians(15 * _in_range(ha_h, "Ángulo horario", -12, 12))

    sin_alt = math.sin(lat) * math.sin(dec) + math.cos(lat) * math.cos(dec) * math.cos(ha)
    alt = math.degrees(math.asin(max(-1.0, min(1.0, sin_alt))))
    east = -math.cos(dec) * math.sin(ha)
    north = math.sin(dec) * math.cos(lat) - math.cos(dec) * math.sin(lat) * math.cos(ha)
    if math.hypot(east, north) < 1e-12:
        return alt, None  # Cenit/nadir: azimut indeterminado.
    return alt, math.degrees(math.atan2(east, north)) % 360
