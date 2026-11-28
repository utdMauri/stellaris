from datetime import date, datetime, time, timezone
import importlib
import importlib.util
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import streamlit as st

from audio import warning_wav

from telescope import parse_ra, parse_dec, format_ra, format_dec, calculate_optics
from mount import validate_mount, equatorial_trajectory, check_equatorial_path, sidereal_tracking

try:
    from streamlit_folium import st_folium
    from map_picker import (
        build_base_map,
        build_marker_group,
        clamp_lat,
        lookup_elevation,
        lookup_timezone,
        normalize_lon,
    )
    MAP_PICKER_AVAILABLE = True
except ImportError:
    MAP_PICKER_AVAILABLE = False

st.set_page_config(
    page_title="STELLARIS · Observatorio virtual",
    page_icon="🔭",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.html("""
<style>
.stellaris-hero {
    position: relative;
    overflow: hidden;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 1.5rem;
    padding: 1.6rem 2rem 1.75rem;
    margin: 0 0 1.35rem;
    border: 1px solid #30425E;
    border-radius: 22px;
    background: radial-gradient(ellipse at 94% 18%, #22345B 0%, transparent 55%),
                linear-gradient(145deg, #141E35 0%, #0B1425 64%, #10192C 100%);
}
.stellaris-hero-copy { position: relative; z-index: 1; max-width: 760px; }
.stellaris-eyebrow {
    font-size: 0.73rem;
    font-weight: 650;
    letter-spacing: 0.19em;
    color: #B7A6F6;
    margin-bottom: 0.45rem;
}
.stellaris-hero h1 {
    color: #F2F5FF;
    font-size: clamp(2rem, 4.2vw, 3.45rem);
    font-weight: 750;
    line-height: 1.08;
    letter-spacing: -0.045em;
    margin: 0 0 0.65rem;
    padding: 0;
}
.stellaris-hero h1 span { color: #B7A6F6; }
.stellaris-subtitle {
    color: #D5DFF4;
    font-size: 1.04rem;
    line-height: 1.5;
    margin: 0 0 1.05rem;
}
.stellaris-chips { display: flex; flex-wrap: wrap; gap: 0.45rem; }
.stellaris-chip {
    display: inline-block;
    color: #DCE5FA;
    background: rgba(163,181,233,0.07);
    border: 1px solid #35496B;
    padding: 0.3rem 0.65rem;
    font-size: 0.75rem;
    border-radius: 99px;
}
.stellaris-orbit {
    position: relative;
    display: grid;
    place-items: center;
    flex-shrink: 0;
    width: clamp(92px, 14vw, 170px);
    aspect-ratio: 1;
    margin: 0.25rem 0.35rem;
    color: #EAF0FF;
    border: 1px solid #4B648A;
    border-radius: 50%;
    box-shadow: 0 0 36px rgba(140,159,229,0.12), inset 0 0 20px rgba(124,152,214,0.08);
}
.stellaris-orbit::before {
    position: absolute;
    content: "";
    inset: 15%;
    border: 1px solid #536991;
    border-radius: 50%;
}
.stellaris-orbit::after {
    position: absolute;
    content: "";
    inset: 27%;
    border: 1px solid #6D7DA4;
    border-radius: 50%;
}
.stellaris-orbit-core {
    position: relative;
    z-index: 1;
    font-size: clamp(2rem, 4.2vw, 3.55rem);
    line-height: 1;
    color: #E1DCFF;
    text-shadow: 0 0 18px #9FAAF4;
}
@media (max-width: 650px) {
    .stellaris-hero { padding: 1.2rem 1.1rem; gap: 0.5rem; }
    .stellaris-orbit { display: none; }
    .stellaris-subtitle { font-size: 0.94rem; }
}
</style>
<div class="stellaris-hero">
    <div class="stellaris-hero-copy">
        <div class="stellaris-eyebrow">OBSERVATORIO VIRTUAL · COAFINA 2026 / RETO 11</div>
        <h1>STELLARIS<span>.</span></h1>
        <p class="stellaris-subtitle">Planifica el cielo antes de apuntar. Explora, valida y simula tu próximo campo de observación.</p>
        <div class="stellaris-chips">
            <span class="stellaris-chip">Simulación formativa</span>
            <span class="stellaris-chip">Montura ecuatorial idealizada</span>
            <span class="stellaris-chip">Sin conexión a hardware</span>
        </div>
    </div>
    <div class="stellaris-orbit" aria-hidden="true">
        <span class="stellaris-orbit-core">✦</span>
    </div>
</div>
""")

MODULES = {
    "astro": importlib.util.find_spec("astro") is not None,
    "catalog": importlib.util.find_spec("catalog") is not None,
    "motion": importlib.util.find_spec("motion") is not None,
    "plots": importlib.util.find_spec("plots") is not None,
}


def load_module(name: str):
    """Importa un módulo del proyecto solo si ya está integrado en el repositorio."""
    if not MODULES.get(name, False):
        return None
    return importlib.import_module(name)


def load_gaia_field(catalog_mod, cfg: dict):
    """Invoca la función de consulta de catalog.py y devuelve (DataFrame, metadatos)."""
    for fn_name in ("query_field", "load_field", "get_field", "query_gaia", "get_stars"):
        fn = getattr(catalog_mod, fn_name, None)
        if callable(fn):
            out = fn(cfg["ra_deg"], cfg["dec_deg"], cfg["radius_deg"], cfg["mag_limit"])
            if isinstance(out, tuple) and len(out) == 2:
                return out[0], out[1]
            return out, {"source": "Gaia DR3"}
    raise AttributeError(
        "No se encontró una función de consulta esperada en catalog.py "
        "(query_field, load_field, get_field, query_gaia o get_stars)."
    )


OBS_DEFAULTS = {
    "obs_lat": -1.67,
    "obs_lon": -78.65,
    "obs_height_m": 2750.0,
    "obs_zone": "America/Guayaquil",
}
for _k, _v in OBS_DEFAULTS.items():
    st.session_state.setdefault(_k, _v)

if "pending_obs" in st.session_state:
    _pending = st.session_state.pop("pending_obs")
    st.session_state["obs_lat"] = _pending["lat"]
    st.session_state["obs_lon"] = _pending["lon"]
    if _pending.get("height_m") is not None:
        st.session_state["obs_height_m"] = _pending["height_m"]
    if _pending.get("zone"):
        st.session_state["obs_zone"] = _pending["zone"]
    st.toast("Ubicación del observatorio actualizada. Pulsa Calcular para aplicar.", icon="📍")


@st.dialog("Seleccionar observatorio en el mapa", width="large")
def open_map_picker() -> None:
    st.caption(
    "Haz clic en cualquier punto del mapa para elegir el observatorio. "
    "Puedes alternar entre mapa estándar, satélite y topográfico con el botón de capas (arriba a la derecha)."
    )

    nonce = st.session_state.get("map_dialog_nonce", 0)
    map_key = f"observatory_map_{nonce}"
    init_lat, init_lon = st.session_state.get(
        "map_init_pos",
        (st.session_state["obs_lat"], st.session_state["obs_lon"]),
    )

    prev_state = st.session_state.get(map_key)
    clicked = prev_state.get("last_clicked") if isinstance(prev_state, dict) else None

    if clicked:
        sel_lat = clamp_lat(clicked["lat"])
        sel_lon = normalize_lon(clicked["lng"])
    else:
        sel_lat, sel_lon = init_lat, init_lon

    base_map = build_base_map(init_lat, init_lon, zoom_start=5)
    marker_group = build_marker_group(sel_lat, sel_lon)

    map_data = st_folium(
        base_map,
        feature_group_to_add=marker_group,
        height=420,
        use_container_width=True,
        returned_objects=["last_clicked"],
        key=map_key,
    )

    if isinstance(map_data, dict) and map_data.get("last_clicked"):
        clicked = map_data["last_clicked"]
        sel_lat = clamp_lat(clicked["lat"])
        sel_lon = normalize_lon(clicked["lng"])

    elev_fallback = False
    if clicked:
        sel_zone = lookup_timezone(sel_lat, sel_lon) or st.session_state["obs_zone"]
        with st.spinner("Consultando elevación del terreno..."):
            fetched_elev = lookup_elevation(sel_lat, sel_lon)
        if fetched_elev is None:
            sel_height = st.session_state["obs_height_m"]
            elev_fallback = True
        else:
            sel_height = fetched_elev
    else:
        sel_zone = st.session_state["obs_zone"]
        sel_height = st.session_state["obs_height_m"]

    m1, m2, m3, m4 = st.columns([1, 1, 0.9, 1.8])
    m1.metric("Latitud", f"{sel_lat:.4f}°", border=True)
    m2.metric("Longitud", f"{sel_lon:.4f}°", border=True)
    m3.metric("Altitud", f"{sel_height:.0f} m", border=True)
    m4.metric("Zona IANA", sel_zone, border=True)

    if elev_fallback:
        st.caption(
            "No se pudo consultar la elevación en línea; se conservará la altitud actual "
            "(puedes ajustarla manualmente en el panel lateral)."
        )

    b1, b2 = st.columns(2)
    if b1.button("Aplicar ubicación", type="primary", width="stretch"):
        st.session_state["pending_obs"] = {
            "lat": round(sel_lat, 4),
            "lon": round(sel_lon, 4),
            "height_m": float(sel_height),
            "zone": sel_zone,
        }
        st.rerun()
    if b2.button("Cancelar", width="stretch"):
        st.rerun()

st.sidebar.markdown("## Plan de observación")
st.sidebar.caption("Configura los parámetros y pulsa Calcular para comenzar.")

if MAP_PICKER_AVAILABLE:
    if st.sidebar.button("🗺️ Elegir observatorio en el mapa", width="stretch"):
        st.session_state["map_dialog_nonce"] = st.session_state.get("map_dialog_nonce", 0) + 1
        st.session_state["map_init_pos"] = (
            st.session_state["obs_lat"],
            st.session_state["obs_lon"],
        )
        open_map_picker()

with st.sidebar.form("setup"):
    with st.expander("01 · Observatorio", expanded=True):
        lat = st.number_input("Latitud (°)", min_value=-90.0, max_value=90.0, step=0.01, format="%.4f",
                              key="obs_lat",
                              help="Latitud del observador. Norte positivo y sur negativo.")
        lon = st.number_input("Longitud (°)", min_value=-180.0, max_value=180.0, step=0.01, format="%.4f",
                              key="obs_lon",
                              help="Longitud geográfica. Este positivo y oeste negativo.")
        height_m = st.number_input("Altitud (m)", min_value=-500.0, max_value=9000.0, step=10.0,
                                   key="obs_height_m",
                                   help="Altura del lugar de observación en metros.")

    with st.expander("02 · Fecha y hora local", expanded=True):
        day = st.date_input("Fecha", value=date(2026, 11, 27))
        hour = st.time_input("Hora local", value=time(21, 0))
        zone = st.text_input("Zona horaria (IANA)",
                             key="obs_zone",
                             help="Ejemplo: America/Guayaquil. La fecha y hora se convertirán a UTC.")

    with st.expander("03 · Objetivo celeste (ICRS)", expanded=True):
        ra_text = st.text_input(
            "Ascensión recta (h:m:s)",
            value="03:47:00",
            help="Horas, minutos y segundos."
        )

        dec_text = st.text_input(
            "Declinación (°:′:″)",
            value="+24:07:12",
            help="Grados, minutos y segundos de arco. Incluye el signo."
        )

        try:
            ra_deg = parse_ra(ra_text)
            dec_deg = parse_dec(dec_text)
        except ValueError as exc:
            st.error(f"Coordenadas inválidas: {exc}")
            ra_deg = None
            dec_deg = None
        st.caption("Valores iniciales: dirección aproximada al centro de las Pléyades (M45).")

    with st.expander("04 · Reposo y límites", expanded=False):
        st.caption("Montura ecuatorial idealizada")

        park_ha = st.number_input(
            "Ángulo horario de reposo (h)",
            min_value=-12.0,
            max_value=12.0,
            value=-2.0,
            step=0.1
        )

        park_dec = st.number_input(
            "Declinación de reposo (°)",
            min_value=-90.0,
            max_value=90.0,
            value=0.0,
            step=1.0
        )
        min_alt = st.number_input("Altitud mínima (°)", min_value=0.0, max_value=89.0, value=10.0, step=1.0)
        max_alt = st.number_input("Altitud máxima (°)", min_value=1.0, max_value=90.0, value=85.0, step=1.0)
        max_ha = st.number_input(
            "Límite de ángulo horario (h)",
            min_value=0.1,
            max_value=4.0,
            value=4.0,
            step=0.1
        )

        min_dec = st.number_input(
            "Declinación mínima (°)",
            min_value=-90.0,
            max_value=90.0,
            value=-90.0,
            step=1.0
        )

        max_dec = st.number_input(
            "Declinación máxima (°)",
            min_value=-90.0,
            max_value=90.0,
            value=90.0,
            step=1.0
        )

        st.caption(
            "Los límites dependen de las características "
            "del instrumento. El reto establece un límite "
            "máximo de ±4 horas."
        )

    with st.expander("05 · Óptica del telescopio", expanded=False):

        aperture_mm = st.number_input(
            "Apertura del telescopio (mm)",
            min_value=20.0,
            max_value=2000.0,
            value=150.0,
            step=10.0
        )

        focal_length_mm = st.number_input(
            "Distancia focal del telescopio (mm)",
            min_value=100.0,
            max_value=20000.0,
            value=1000.0,
            step=50.0
        )

        eyepiece_mm = st.number_input(
            "Distancia focal del ocular (mm)",
            min_value=2.0,
            max_value=60.0,
            value=25.0,
            step=1.0
        )

        apparent_fov_deg = st.number_input(
            "Campo aparente del ocular (°)",
            min_value=20.0,
            max_value=120.0,
            value=50.0,
            step=5.0
        )

    with st.expander("06 · Campo Gaia", expanded=False):
        optics = calculate_optics(
            aperture_mm,
            focal_length_mm,
            eyepiece_mm,
            apparent_fov_deg
        )

        radius_deg = optics["field_radius_deg"]

        st.caption(
            "El radio de búsqueda en Gaia DR3 se calcula "
            "a partir de la configuración óptica del telescopio."
        )
        mag_limit = st.number_input("Magnitud límite (G)", min_value=1.0, max_value=21.0, value=15.0, step=0.5,
                                    help="Número G máximo de las fuentes que se consultarán. Valores G menores corresponden a fuentes más brillantes.")

    submitted = st.form_submit_button("Calcular", type="primary", width="stretch")

sound_enabled = st.sidebar.checkbox("Activar aviso sonoro en bloqueos", value=True,
                                    help="Reproduce una alerta además del mensaje visual; puedes silenciarla.")

with st.sidebar.expander("Estado de módulos", expanded=False):
    for mod_name, available in MODULES.items():
        badge = "Conectado" if available else "Pendiente de integración"
        icon = "🟢" if available else "🟡"
        st.write(f"{icon} `{mod_name}.py`: {badge}")


def trigger_warning_audio(autoplay: bool = True) -> None:
    """Muestra y reproduce el tono de alerta si el sonido está activado."""
    if sound_enabled:
        st.audio(warning_wav(), format="audio/wav", autoplay=autoplay)


if submitted:
    for key in ("config", "result", "astro_errors", "gaia_df", "gaia_meta", "track_df"):
        st.session_state.pop(key, None)
    st.session_state["slew_progress"] = 0

    input_errors: list[str] = []
    if not (0.0 <= min_alt < max_alt <= 90.0):
        input_errors.append("Se requiere 0° ≤ altitud mínima < altitud máxima ≤ 90°.")

    from astro import ideal_altaz

    park_alt, park_az = ideal_altaz(
        lat,
        park_dec,
        park_ha
    )

    if not (min_alt <= park_alt <= max_alt):
        input_errors.append("La altitud de reposo debe estar dentro de los límites de altura.")

    utc = None
    try:
        tz = ZoneInfo(zone.strip())
        local_dt = datetime.combine(day, hour, tzinfo=tz)
        utc = local_dt.astimezone(timezone.utc)
    except ZoneInfoNotFoundError:
        input_errors.append(f"Zona horaria no reconocida: '{zone}'. Ejemplo: America/Guayaquil")
    except Exception as exc:
        input_errors.append(f"Fecha u hora inválida: {exc}")

    if ra_deg is None or dec_deg is None:
        input_errors.append(
            "Introduce coordenadas astronómicas válidas"
        )

    if min_alt >= max_alt:
        input_errors.append(
            "La altitud mínima debe ser menor que la máxima."
        )

    if min_dec >= max_dec:
        input_errors.append(
            "La declinación mínima debe ser menor que la máxima."
        )

    if not 0.05 <= radius_deg <= 2.0:
        input_errors.append(
            "La configuración óptica produce un radio fuera "
            "del rango de consulta Gaia de 0.05° a 2°. "
            "Modifica la distancia focal o el ocular."
        )

    if input_errors:
        for err in input_errors:
            st.error(err)
        trigger_warning_audio(autoplay=True)
    else:
        cfg = {
            "lat": float(lat),
            "lon": float(lon),
            "height_m": float(height_m),
            "utc": utc,
            "zone": zone.strip(),
            "ra_deg": 0.0 if ra_deg == 360.0 else float(ra_deg),
            "dec_deg": float(dec_deg),
            "park_ha": float(park_ha),
            "park_dec": float(park_dec),
            "max_ha": float(max_ha),
            "min_dec": float(min_dec),
            "max_dec": float(max_dec),
            "min_alt": float(min_alt),
            "max_alt": float(max_alt),
            "radius_deg": float(radius_deg),
            "aperture_mm": float(aperture_mm),
            "focal_length_mm": float(focal_length_mm),
            "eyepiece_mm": float(eyepiece_mm),
            "apparent_fov_deg": float(apparent_fov_deg),
            "optics": optics,
            "mag_limit": float(mag_limit),
        }
        st.session_state["config"] = cfg

        for key in (
            "result",
            "astro_errors",
            "gaia_df",
            "gaia_meta",
            "track_df"
        ):
            st.session_state.pop(key, None)

        astro_mod = load_module("astro")
        if astro_mod is not None:
            try:
                res = astro_mod.calculate(
                    cfg["lat"],
                    cfg["lon"],
                    cfg["height_m"],
                    cfg["utc"],
                    cfg["ra_deg"],
                    cfg["dec_deg"],
                )
                errs = validate_mount(
                    res,
                    cfg["dec_deg"],
                    min_alt=cfg["min_alt"],
                    max_alt=cfg["max_alt"],
                    max_ha=cfg["max_ha"],
                    min_dec=cfg["min_dec"],
                    max_dec=cfg["max_dec"]
                )
                st.session_state["result"] = res
                st.session_state["astro_errors"] = errs
            except Exception as exc:
                st.error(f"Error al ejecutar astro.py: {exc}")
                trigger_warning_audio(autoplay=True)

cfg = st.session_state.get("config")
result = st.session_state.get("result")
astro_errors = st.session_state.get("astro_errors", [])

if cfg is not None:
    st.caption(
        f"**Observación activa** · RA {format_ra(cfg['ra_deg'])} · Dec {format_dec(cfg['dec_deg'])} "
        f"· {cfg['utc'].strftime('%d/%m/%Y %H:%M UTC')}"
    )
else:
    st.caption("**Estación de observación** · Configura la sesión en el panel lateral.")

tab_estado, tab_tray, tab_campo, tab_seg, tab_ciencia = st.tabs(
    ["Estado", "Trayectoria", "Campo Gaia", "Seguimiento", "Ciencia"]
)

with tab_estado:
    st.subheader("Estado de la observación")
    st.caption("Determina la orientación del telescopio y comprueba las restricciones del reto.")
    if cfg is None:
        with st.container(border=True):
            st.markdown("### Tu primera observación")
            st.markdown(
                "1. Define el observatorio y la hora local.\n"
                "2. Selecciona las coordenadas y los límites del instrumento.\n"
                "3. Pulsa **Calcular** y explora las demás pestañas."
            )
        st.info("Puedes comenzar con los valores de demostración de las Pléyades (M45).")
    else:
        st.caption(
            f"Instante UTC: **{cfg['utc'].strftime('%Y-%m-%d %H:%M:%S UTC')}** | "
            f"Observatorio: ({cfg['lat']:.4f}°, {cfg['lon']:.4f}°, {cfg['height_m']:.0f} m) | "
            f"Objetivo ICRS: RA {format_ra(cfg['ra_deg'])}, Dec {format_dec(cfg['dec_deg'])}"
        )
        if not MODULES["astro"]:
            st.warning(
                "Configuración guardada, pero `astro.py` aún está pendiente de integración en `main`."
            )
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("RA", f"{cfg['ra_deg']:.2f}°", border=True)
            c2.metric("Dec", f"{cfg['dec_deg']:.2f}°", border=True)
            c3.metric("Alt. mínima", f"{cfg['min_alt']:.1f}°", border=True)
            c4.metric("Alt. máxima", f"{cfg['max_alt']:.1f}°", border=True)
        elif result is not None:
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Altitud", f"{result['alt_deg']:.2f}°", border=True)
            c2.metric("Azimut", f"{result['az_deg']:.2f}°", border=True)
            c3.metric("Ángulo horario (H)", f"{result['ha_h']:+.2f} h", border=True)
            c4.metric("LST", f"{result['lst_h']:.2f} h", border=True)

            if astro_errors:
                st.error("APUNTAMIENTO BLOQUEADO: " + "; ".join(astro_errors))
                trigger_warning_audio(autoplay=submitted)
            else:
                st.success(
                    "APUNTAMIENTO PERMITIDO: el objetivo cumple los límites de altitud y ángulo horario."
                )

    if cfg is not None and "optics" in cfg:

        st.divider()
        st.subheader("Configuración óptica")

        optical = cfg["optics"]

        o1, o2, o3 = st.columns(3)

        o1.metric(
            "Aumentos",
            f"{optical['magnification']:.1f}×"
        )

        o2.metric(
            "Relación focal",
            f"f/{optical['focal_ratio']:.2f}"
        )

        o3.metric(
            "Campo de visión",
            f"{optical['true_fov_deg']:.3f}°"
        )

        o4, o5, o6 = st.columns(3)

        o4.metric(
            "Resolución teórica",
            f"{optical['resolution_arcsec']:.3f}″"
        )

        o5.metric(
            "Pupila de salida",
            f"{optical['exit_pupil_mm']:.2f} mm"
        )

        o6.metric(
            "Radio de consulta Gaia",
            f"{optical['field_radius_deg']:.3f}°"
        )

        st.caption(
            "Modelo óptico idealizado. Resolución calculada "
            "mediante el criterio de Rayleigh a 550 nm. "
            "El campo de visión es una aproximación."
        )

with tab_tray:
    st.subheader("Trayectoria de apuntamiento")
    st.caption("Visualiza el recorrido desde la posición de reposo hasta la dirección del objetivo.")
    missing = [m for m in ("astro", "motion", "plots") if not MODULES[m]]
    if cfg is None:
        st.info("Configura los parámetros en la barra lateral y pulsa **Calcular**.")
    elif missing:
        st.info(
            "Módulos pendientes para mostrar la trayectoria: "
            + ", ".join(f"`{m}.py`" for m in missing)
            + "."
        )
    elif result is None:
        st.warning("No hay un cálculo astronómico válido disponible.")
    elif astro_errors:
        st.warning("Trayectoria bloqueada: el objetivo no cumple las restricciones en **Estado**.")
    else:
        motion_mod = load_module("motion")
        plots_mod = load_module("plots")
        path = equatorial_trajectory(
            cfg["lat"],
            cfg["park_ha"],
            cfg["park_dec"],
            result["ha_h"],
            cfg["dec_deg"],
            n=101
        )

        path_errors = [
            f"Punto {item['point']}: {item['reason']}"
            for item in check_equatorial_path(
                path,
                min_alt=cfg["min_alt"],
                max_alt=cfg["max_alt"],
                max_ha=cfg["max_ha"],
                min_dec=cfg["min_dec"],
                max_dec=cfg["max_dec"]
            )
        ]

        if path_errors:
            st.error("TRAYECTORIA BLOQUEADA: " + "; ".join(path_errors))
            trigger_warning_audio(autoplay=submitted)
            fig = plots_mod.sky_path(path, cfg["min_alt"], cfg["max_alt"], allowed=False)
            st.plotly_chart(fig, width="stretch", theme=None)
        else:
            progreso = st.slider(
                "Progreso del apuntamiento (%)",
                min_value=0,
                max_value=100,
                step=1,
                key="slew_progress",
            )
            idx = round((progreso / 100) * (len(path) - 1))
            punto = path.iloc[idx]

            c1, c2, c3 = st.columns(3)
            c1.metric("Avance", f"{progreso} %", border=True)
            c2.metric("Altitud actual", f"{punto['alt_deg']:.2f}°", border=True)
            c3.metric("Azimut actual", f"{punto['az_deg']:.2f}°", border=True)
            e1, e2, e3 = st.columns(3)

            e1.metric(
                "Ángulo horario",
                f"{punto['ha_h']:+.3f} h",
                border=True
            )

            e2.metric(
                "Eje polar",
                f"{punto['polar_angle_deg']:+.2f}°",
                border=True
            )

            e3.metric(
                "Declinación actual",
                format_dec(punto["dec_deg"]),
                border=True
            )

            fig = plots_mod.sky_path(
                path,
                cfg["min_alt"],
                cfg["max_alt"],
                allowed=True,
                current_idx=idx,
            )
            st.plotly_chart(fig, width="stretch", theme=None)

with tab_campo:
    st.subheader("Explorador del cielo · Gaia DR3")
    st.caption("Visualiza las fuentes del catálogo dentro del campo angular seleccionado.")
    missing = [m for m in ("catalog", "plots") if not MODULES[m]]
    if cfg is None:
        st.info("Configura los parámetros en la barra lateral y pulsa **Calcular**.")
    elif missing:
        st.info(
            "Módulos pendientes para mostrar el campo estelar: "
            + ", ".join(f"`{m}.py`" for m in missing)
            + "."
        )
    else:
        catalog_mod = load_module("catalog")
        plots_mod = load_module("plots")

        if st.button("Cargar campo Gaia DR3", type="primary", width="content"):
            with st.spinner("Consultando catálogo Gaia DR3..."):
                try:
                    df_gaia, meta = load_gaia_field(catalog_mod, cfg)
                    st.session_state["gaia_df"] = df_gaia
                    st.session_state["gaia_meta"] = meta
                except Exception as exc:
                    st.error(f"No se pudo cargar el campo Gaia: {exc}")
                    trigger_warning_audio(autoplay=True)

        gaia_df = st.session_state.get("gaia_df")
        gaia_meta = st.session_state.get("gaia_meta")
        if gaia_df is None:
            st.info("Pulsa **Cargar campo Gaia DR3** para proyectar las estrellas del campo.")
        else:
            if isinstance(gaia_meta, dict) and gaia_meta:
                st.caption(" | ".join(f"**{k}:** {v}" for k, v in gaia_meta.items()))
            f1, f2, f3 = st.columns(3)
            f1.metric("Fuentes cargadas", f"{len(gaia_df):,}", border=True)
            f2.metric("Radio angular", f"{cfg['radius_deg']:g}°", border=True)
            f3.metric("Magnitud límite G", f"{cfg['mag_limit']:g}", border=True)

            vista = st.radio(
                "Vista del campo estelar",
                ["Científica", "Ocular"],
                horizontal=True,
                key="gaia_visual_mode",
                help="La vista ocular oculta las escalas y la leyenda para observar el cielo. "
                     "Ambas vistas conservan las mismas estrellas y sus coordenadas.",
            )
            fig = plots_mod.star_field(
                gaia_df,
                cfg["ra_deg"],
                cfg["dec_deg"],
                cfg["radius_deg"],
                mag_limit=cfg["mag_limit"],
            )
            if vista == "Ocular":
                fig.update_xaxes(visible=False)
                fig.update_yaxes(visible=False)
                fig.update_layout(showlegend=False, margin=dict(l=20, r=20, t=80, b=25))
                for tr in fig.data:
                    if tr.type in ("scatter", "scattergl"):
                        tr.marker.showscale = False

            st.plotly_chart(fig, width="stretch", theme=None)
            st.caption(
                "Datos astronómicos: ESA/Gaia/DPAC (Gaia DR3). "
                "El tamaño de los puntos y los halos codifica visualmente el brillo; "
                "no representa el tamaño físico de las estrellas. BP − RP: color aproximado."
            )
            with st.expander("Ver fuentes del campo (top 20 más brillantes)"):
                if "phot_g_mean_mag" in gaia_df.columns:
                    st.dataframe(gaia_df.sort_values("phot_g_mean_mag").head(20), width="stretch", hide_index=True)
                else:
                    st.dataframe(gaia_df.head(20), width="stretch", hide_index=True)

with tab_seg:
    st.subheader("Seguimiento temporal")
    st.caption("Explora cómo cambia la posición del objetivo durante el intervalo de observación.")
    missing = [m for m in ("astro", "motion", "plots") if not MODULES[m]]
    if cfg is None:
        st.info("Configura los parámetros en la barra lateral y pulsa **Calcular**.")
    elif missing:
        st.info(
            "Módulos pendientes para simular el seguimiento: "
            + ", ".join(f"`{m}.py`" for m in missing)
            + "."
        )
    else:
        motion_mod = load_module("motion")
        plots_mod = load_module("plots")

        col_dur, col_step = st.columns(2)
        duration_min = col_dur.number_input("Duración (min)", min_value=15, max_value=480, value=120, step=15)
        step_min = col_step.number_input("Paso de muestreo (min)", min_value=1, max_value=30, value=5, step=1)

        if st.button("Simular seguimiento", type="primary"):
            try:
                track_df = sidereal_tracking(
                    latitude_deg=cfg["lat"],
                    initial_ha_h=result["ha_h"],
                    dec_deg=cfg["dec_deg"],
                    duration_min=int(duration_min),
                    step_min=int(step_min),
                    min_alt=cfg["min_alt"],
                    max_alt=cfg["max_alt"],
                    max_ha=cfg["max_ha"],
                    min_dec=cfg["min_dec"],
                    max_dec=cfg["max_dec"]
                )

                from datetime import timedelta

                track_df["time"] = [
                    cfg["utc"] + timedelta(minutes=float(m))
                    for m in track_df["minute"]
                ]
                st.session_state["track_df"] = track_df
            except Exception as exc:
                st.error(f"Error al simular seguimiento: {exc}")
                trigger_warning_audio(autoplay=True)

        track_df = st.session_state.get("track_df")
        if track_df is None:
            st.info("Pulsa **Simular seguimiento** para evaluar la evolución temporal del objetivo.")
        else:
            blocked = track_df.loc[~track_df["allowed"]]
            s1, s2, s3 = st.columns(3)
            s1.metric("Muestras evaluadas", str(len(track_df)), border=True)
            s2.metric("Muestras permitidas", f"{len(track_df) - len(blocked)}/{len(track_df)}", border=True)
            first_label = "Sin bloqueo" if blocked.empty else f"{int(blocked.iloc[0]['minute'])} min"
            s3.metric("Primer bloqueo", first_label, border=True)
            if blocked.empty:
                st.success("Seguimiento permitido durante toda la ventana seleccionada.")
            else:
                first_bad = blocked.iloc[0]
                st.warning(
                    f"Primer bloqueo a los **{int(first_bad['minute'])} min** "
                    f"({first_bad['time'].strftime('%H:%M UTC')}): {first_bad['reason']}"
                )
            fig = plots_mod.tracking_plot(
                track_df,
                cfg["min_alt"],
                cfg["max_alt"],
                max_ha=cfg["max_ha"]
            )
            st.plotly_chart(fig, width="stretch", theme=None)
            with st.expander("Tabla de muestras de seguimiento"):
                st.dataframe(track_df, width="stretch", hide_index=True)

with tab_ciencia:
    st.subheader("Base astronómica y alcance de la simulación")
    st.markdown(
        """
        **STELLARIS** modela el apuntamiento y seguimiento de una **montura ecuatorial idealizada**
        con fines formativos. No envía comandos a telescopios reales ni modela errores mecánicos,
        refracción atmosférica avanzada o guiado fino.
        """
    )

    st.markdown("#### 1. Tiempo y ángulo horario")
    st.markdown(
        "La fecha y hora local se convierten a **UTC** usando la zona horaria IANA. A partir del instante y la "
        "longitud del observatorio se obtiene el **Tiempo Sidéreo Local (LST)** y el **ángulo horario** "
        "del objetivo:"
    )
    st.latex(r"H = \mathrm{LST} - \alpha")
    st.markdown(
        r"En esta expresión, $\alpha$ corresponde a la ascensión recta aparente en un marco coherente con el LST. "
        r"El límite del reto es $|H| \le 4\text{ h}$: una restricción angular de 60° a cada lado del meridiano, "
        "no una duración máxima de observación. Astropy realiza las transformaciones de referencia."
    )

    st.divider()
    st.markdown("#### 2. Coordenadas horizontales y límites de seguridad")
    st.markdown(
        r"Las coordenadas ecuatoriales $(\alpha, \delta)$ en ICRS se transforman a coordenadas "
        r"horizontales locales $(\text{Alt}, \text{Az})$. Para aprobar el apuntamiento y cada punto "
        "de la trayectoria se exige:"
    )
    st.latex(r"h_{\min} \le \mathrm{Alt} \le h_{\max}")
    st.markdown(
        "Los límites son restricciones configurables de un modelo idealizado. No constituyen una garantía "
        "de seguridad mecánica para un instrumento real ni incluyen obstáculos del observatorio."
    )

    st.divider()
    st.markdown("#### 3. Trayectoria en cielo")
    st.markdown(
        r"El desplazamiento desde la posición de reposo $(\text{Alt}_0, \text{Az}_0)$ hasta el objetivo "
        "interpola la altitud de forma lineal y toma el **camino angular más corto en azimut**, "
        r"manejando el cruce continuo por $0^\circ / 360^\circ$."
    )

    st.divider()
    st.markdown("#### 4. Proyección gnomónica del campo estelar (Gaia DR3)")
    st.markdown(
        r"Las estrellas del catálogo alrededor de $(\alpha_0, \delta_0)$ se proyectan sobre el plano "
        "tangente a la esfera celeste con escala 1:1 (Este a la izquierda, Norte arriba). El tamaño de "
        r"cada punto refleja su magnitud aparente $G$ y el tono asignado a partir de $BP - RP$ es solo "
        "una **referencia aproximada de color** (no representa una temperatura efectiva exacta)."
    )

    st.divider()
    st.markdown("#### Fuentes y validación")
    st.markdown(
        "El motor utiliza [Astropy](https://docs.astropy.org/) y el campo estelar se basa "
        "en datos de [Gaia DR3](https://gea.esac.esa.int/archive/), con crédito a ESA/Gaia/DPAC. "
        "La comprobación frente a [Stellarium](https://stellarium.org/) debe realizarse "
        "usando la misma ubicación, tiempo y sistema de referencia."
    )

st.divider()
st.caption("STELLARIS · CoAfina 2026 · Simulación educativa de observaciones astronómicas.")