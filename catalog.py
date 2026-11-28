import pandas as pd
import numpy as np
from astropy.coordinates import SkyCoord
from astropy import units as u
from astroquery.gaia import Gaia
from astroquery.vizier import Vizier

def query_field(ra_deg, dec_deg, radius_deg, mag_limit):
    if not (0 <= ra_deg <= 360):
        raise ValueError("RA debe estar entre 0 y 360 grados.")
    if not (-90 <= dec_deg <= 90):
        raise ValueError("Dec debe estar entre -90 y 90 grados.")
    if not (0 < radius_deg <= 2):
        raise ValueError("El radio debe ser mayor a 0 y menor o igual a 2 grados.")
    if not np.isfinite(mag_limit):
        raise ValueError("La magnitud límite debe ser un número válido.")

    try:
        q = f"""
        SELECT TOP 3000 source_id, ra, dec,
               phot_g_mean_mag, bp_rp
        FROM gaiadr3.gaia_source
        WHERE 1 = CONTAINS(
            POINT('ICRS', ra, dec),
            CIRCLE('ICRS', {float(ra_deg)}, {float(dec_deg)}, {float(radius_deg)}))
          AND phot_g_mean_mag <= {float(mag_limit)}
        ORDER BY phot_g_mean_mag ASC
        """
        job = Gaia.launch_job_async(q)
        df = job.get_results().to_pandas()
        df["source_id"] = df["source_id"].astype(str)
        return df
    except Exception:
        # Respaldo oficial via VizieR (Mirror Harvard) usando Gaia DR3 (I/355/gaiadr3)
        v = Vizier(
            columns=["Source", "RA_ICRS", "DE_ICRS", "Gmag", "BP-RP"],
            column_filters={"Gmag": f"<={float(mag_limit)}"},
            row_limit=3000,
            vizier_server="vizier.cfa.harvard.edu"
        )
        coord = SkyCoord(ra=float(ra_deg)*u.deg, dec=float(dec_deg)*u.deg, frame="icrs")
        res = v.query_region(coord, radius=float(radius_deg)*u.deg, catalog="I/355/gaiadr3")
        if len(res) == 0:
            return pd.DataFrame(columns=["source_id", "ra", "dec", "phot_g_mean_mag", "bp_rp"])
        df = res[0].to_pandas()
        df = df.rename(columns={
            "Source": "source_id",
            "RA_ICRS": "ra",
            "DE_ICRS": "dec",
            "Gmag": "phot_g_mean_mag",
            "BP-RP": "bp_rp"
        })
        df["source_id"] = df["source_id"].astype(str)
        df = df.sort_values("phot_g_mean_mag", ascending=True).reset_index(drop=True)
        return df[["source_id", "ra", "dec", "phot_g_mean_mag", "bp_rp"]]

def load_cached(path):
    df = pd.read_csv(path, dtype={"source_id": str})
    required = {"source_id", "ra", "dec", "phot_g_mean_mag", "bp_rp"}
    if not required.issubset(df.columns):
        raise ValueError("Columnas Gaia incompletas")
    return df
