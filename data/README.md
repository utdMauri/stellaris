# Datos del Catálogo Gaia DR3

* **Fuente primaria:** ESA Gaia Science Archive — [https://esa.int](https://esa.int) (tabla `gaiadr3.gaia_source`)
* **Fuente de respaldo utilizada (por mantenimiento en ESA Gaia Archive):** CDS VizieR Mirror CfA Harvard — [https://harvard.edu](https://harvard.edu) (catálogo `I/355/gaiadr3`)
* **Fecha y hora de descarga (UTC):** 2026-11-28 01:09 UTC
* **Atribución y Licencia:** Este trabajo utiliza datos de la misión Gaia de la Agencia Espacial Europea (ESA), procesados por el Consorcio de Procesamiento y Análisis de Datos de Gaia (DPAC). Licencia CC BY-NC 3.0 IGO ([https://esa.int](https://esa.int)).

## Archivos guardados
1. **`m45_r1_g15.csv` (Región M45 - Las Pléyades):**
   * Centro: RA = 56.75°, Dec = 24.12°
   * Radio: 1.0° | Magnitud límite (G): <= 15
   * Filas obtenidas: 1591

2. **`m42_r1_g15.csv` (Región M42 - Nebulosa de Orión):**
   * Centro: RA = 83.82°, Dec = -5.39°
   * Radio: 1.0° | Magnitud límite (G): <= 15
   * Filas obtenidas: 1402

## Consulta ADQL / Criterios de búsqueda
```sql
SELECT TOP 3000 source_id, ra, dec, phot_g_mean_mag, bp_rp
FROM gaiadr3.gaia_source
WHERE 1 = CONTAINS(POINT('ICRS', ra, dec), CIRCLE('ICRS', ra_deg, dec_deg, radius_deg))
  AND phot_g_mean_mag <= mag_limit
ORDER BY phot_g_mean_mag ASC
```
