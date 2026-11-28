import numpy as np
import pandas as pd
from datetime import datetime, timedelta


def trajectory(
    start_alt: float,
    start_az: float,
    end_alt: float,
    end_az: float,
    n: int = 100,
) -> pd.DataFrame:
    """Genera una trayectoria altazimutal idealizada por el arco corto de azimut."""
    if isinstance(n, bool) or not isinstance(n, (int, np.integer)) or n < 2:
        raise ValueError("n debe ser un entero mayor o igual a 2.")

    start_alt, start_az, end_alt, end_az = map(
        float, (start_alt, start_az, end_alt, end_az)
    )
    if not np.isfinite([start_alt, start_az, end_alt, end_az]).all():
        raise ValueError("Las coordenadas deben ser números finitos.")

    if not (-90.0 <= start_alt <= 90.0 and -90.0 <= end_alt <= 90.0):
        raise ValueError("Las altitudes deben estar entre -90° y 90°.")

    delta = (end_az - start_az + 180.0) % 360.0 - 180.0
    f = np.linspace(0.0, 1.0, int(n))

    return pd.DataFrame(
        {
            "step": f,
            "alt_deg": start_alt + f * (end_alt - start_alt),
            "az_deg": (start_az + f * delta) % 360.0,
        }
    )


def check_path(path: pd.DataFrame, min_alt: float, max_alt: float) -> list[str]:
    """Verifica que todos los puntos de la trayectoria respeten los límites de altura."""
    min_alt, max_alt = float(min_alt), float(max_alt)
    if not np.isfinite([min_alt, max_alt]).all():
        raise ValueError("Los límites de altitud deben ser números finitos.")
    if not (0.0 <= min_alt < max_alt <= 90.0):
        raise ValueError("Se requiere 0 <= min_alt < max_alt <= 90.")
    if path.empty or "alt_deg" not in path.columns:
        return ["Trayectoria vacía o sin columna 'alt_deg'"]

    h = path["alt_deg"]
    if not np.isfinite(h).all():
        return ["La trayectoria contiene valores no finitos"]
    if ((h < min_alt) | (h > max_alt)).any():
        return ["Trayectoria fuera del rango de altura"]
    return []

def track_target(
    lat: float,
    lon: float,
    height_m: float,
    utc: datetime,
    ra_deg: float,
    dec_deg: float,
    min_alt: float,
    max_alt: float,
    max_ha: float = 4.0,
    duration_min: int = 120,
    step_min: int = 5,
    calc_fn=None,
    val_fn=None,
) -> pd.DataFrame:
    """Simula el seguimiento temporal del objetivo evaluando restricciones en cada muestra."""
    if duration_min < 0 or step_min <= 0:
        raise ValueError("duration_min debe ser >= 0 y step_min > 0.")

    if calc_fn is None or val_fn is None:
        from astro import calculate, validate

        calc_fn = calc_fn or calculate
        val_fn = val_fn or validate

    rows = []
    for minute in range(0, int(duration_min) + 1, int(step_min)):
        t = utc + timedelta(minutes=minute)
        result = calc_fn(lat, lon, height_m, t, ra_deg, dec_deg)
        errors = val_fn(result, min_alt, max_alt, max_ha)
        rows.append(
            dict(
                time=t,
                minute=minute,
                allowed=not errors,
                reason="; ".join(errors) if errors else "Permitido",
                **result,
            )
        )

    return pd.DataFrame(rows)