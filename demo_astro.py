"""Demostración reproducible del motor A; no consulta catálogos."""
from datetime import date, time
from pathlib import Path
import argparse
import csv

from astro import calculate, local_to_utc, validate

LAT, LON, HEIGHT = -1.67, -78.65, 2750.0
RA, DEC = 56.75, 24.12  # Dirección aproximada al centro de M45, ICRS.
ZONE = "America/Guayaquil"
OBSERVATIONS = [
    ("Permitido", date(2026, 11, 27), time(21, 0), 10),
    ("Bajo el horizonte", date(2026, 11, 27), time(14, 0), 10),
    ("Exceso de H con altitud positiva", date(2026, 11, 28), time(4, 0), 10),
    ("Limite instrumental estricto", date(2026, 11, 27), time(21, 0), 50),
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--guardar", action="store_true",
                        help="Guarda docs/casos_motor_A.csv.")
    args = parser.parse_args()
    rows = []
    print("STELLARIS | Motor astronómico")
    print("Observador aproximado: Riobamba. Campo M45, RA=56.75°, Dec=24.12°.")
    print("Límites: altitud máxima 85°, |H| <= 4 h; mínimo según caso.")
    for name, day, hour, lower in OBSERVATIONS:
        utc = local_to_utc(day, hour, ZONE)
        result = calculate(LAT, LON, HEIGHT, utc, RA, DEC)
        errors = validate(result, lower, 85)
        row = {
            "caso": name,
            "fecha_local": day.isoformat(),
            "hora_local": hour.isoformat(),
            "zona": ZONE,
            "utc": utc.isoformat(),
            "lat_deg": LAT,
            "lon_deg": LON,
            "height_m": HEIGHT,
            "ra_deg": RA,
            "dec_deg": DEC,
            "min_alt_deg": lower,
            "max_alt_deg": 85,
            "max_ha_h": 4,
            **{k: round(v, 6) for k, v in result.items()},
            "estado": "BLOQUEADO" if errors else "PERMITIDO",
            "motivo": " | ".join(errors),
        }
        rows.append(row)
        print(f"\n{name} | {day} {hour} | UTC {utc.isoformat()}")
        print(f"  Altitud = {result['alt_deg']:.3f}°")
        print(f"  Azimut  = {result['az_deg']:.3f}°")
        print(f"  H       = {result['ha_h']:+.4f} h")
        print(f"  LST     = {result['lst_h']:.4f} h")
        print(f"  Rango de altitud = {lower}° a 85°")
        print(f"  Estado  = {row['estado']}")
        for error in errors:
            print(f"  - {error}")
    if args.guardar:
        path = Path("docs") / "casos_motor_A.csv"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
        print(f"\nResultados guardados en {path}")


if __name__ == "__main__":
    main()
