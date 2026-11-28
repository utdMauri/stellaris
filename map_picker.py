import json
import math
import urllib.request
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import folium
import streamlit as st
from timezonefinder import TimezoneFinder


def clamp_lat(lat_deg: float) -> float:
    """Restringe la latitud al rango físico [-90, 90]."""
    return max(-90.0, min(90.0, float(lat_deg)))


def normalize_lon(lon_deg: float) -> float:
    """Normaliza cualquier longitud devuelta por el mapa al rango [-180, 180]."""
    lon = ((float(lon_deg) + 180.0) % 360.0) - 180.0
    return 180.0 if lon == -180.0 and lon_deg > 0 else lon


@st.cache_resource
def _get_tz_finder() -> TimezoneFinder:
    return TimezoneFinder()


def lookup_timezone(lat_deg: float, lon_deg: float) -> str | None:
    """Devuelve la zona horaria IANA válida para (lat, lon), o None si falla."""
    try:
        tz_name = _get_tz_finder().timezone_at(lng=float(lon_deg), lat=float(lat_deg))
        if not tz_name:
            return None
        ZoneInfo(tz_name)
        return tz_name
    except (ZoneInfoNotFoundError, Exception):
        return None


@st.cache_data(ttl=3600, show_spinner=False)
def lookup_elevation(lat_deg: float, lon_deg: float) -> float | None:
    """Consulta la elevación del terreno (m) vía Open-Meteo. Devuelve None si falla."""
    url = (
        "https://api.open-meteo.com/v1/elevation"
        f"?latitude={round(float(lat_deg), 4)}&longitude={round(float(lon_deg), 4)}"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "STELLARIS/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=4) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        elev_list = data.get("elevation")
        if isinstance(elev_list, list) and elev_list and elev_list[0] is not None:
            val = float(elev_list[0])
            if math.isfinite(val):
                return max(-500.0, min(9000.0, round(val, 1)))
    except Exception:
        return None
    return None


def build_base_map(lat_deg: float, lon_deg: float, zoom_start: int = 5) -> folium.Map:
    """Construye el mapa base con capas gratuitas sin clave de API."""
    m = folium.Map(
        location=[lat_deg, lon_deg],
        zoom_start=zoom_start,
        tiles=None,
        control_scale=True,
    )
    folium.TileLayer("OpenStreetMap", name="Mapa estándar", show=True).add_to(m)
    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        attr="Tiles © Esri",
        name="Satélite (Esri)",
        show=False,
    ).add_to(m)
    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}",
        attr="Tiles © Esri",
        name="Topográfico (Esri)",
        show=False,
    ).add_to(m)
    folium.LayerControl(position="topright").add_to(m)
    return m


def build_marker_group(lat_deg: float, lon_deg: float) -> folium.FeatureGroup:
    """Crea la capa con el marcador del observatorio (evita resetear el zoom al hacer clic)."""
    fg = folium.FeatureGroup(name="Observatorio")
    folium.Marker(
        location=[lat_deg, lon_deg],
        tooltip=f"Lat {lat_deg:.4f}°, Lon {lon_deg:.4f}°",
        icon=folium.Icon(color="purple", icon="star", prefix="fa"),
    ).add_to(fg)
    return fg