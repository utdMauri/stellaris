from datetime import date, datetime, time, timezone
import importlib
import importlib.util
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import streamlit as st

from audio import warning_wav

st.set_page_config(page_title="STELLARIS", layout="wide")
st.title("STELLARIS | Simulador de observación")
st.caption(
    "Simulación formativa de apuntamiento y seguimiento para una montura "
    "altazimutal idealizada (sin conexión a hardware físico)."
)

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


with st.sidebar.form("setup"):
    st.subheader("Observatorio")
    lat = st.number_input("Latitud (°)", min_value=-90.0, max_value=90.0, value=-1.67, step=0.01, format="%.4f")
    lon = st.number_input("Longitud (°)", min_value=-180.0, max_value=180.0, value=-78.65, step=0.01, format="%.4f")
    height_m = st.number_input("Altitud (m)", min_value=-500.0, max_value=9000.0, value=2750.0, step=10.0)

    st.subheader("Fecha y hora local")
    day = st.date_input("Fecha", value=date(2026, 11, 27))
    hour = st.time_input("Hora local", value=time(21, 0))
    zone = st.text_input("Zona horaria (IANA)", value="America/Guayaquil")

    st.subheader("Objetivo (ICRS)")
    ra_deg = st.number_input("RA (°)", min_value=0.0, max_value=360.0, value=56.75, step=0.1, format="%.4f")
    dec_deg = st.number_input("Dec (°)", min_value=-90.0, max_value=90.0, value=24.12, step=0.1, format="%.4f")

    st.subheader("Posición de reposo y límites")
    park_alt = st.number_input("Altitud de reposo (°)", min_value=0.0, max_value=90.0, value=30.0, step=1.0)
    park_az = st.number_input("Azimut de reposo (°)", min_value=0.0, max_value=360.0, value=0.0, step=1.0)
    min_alt = st.number_input("Altitud mínima (°)", min_value=0.0, max_value=89.0, value=10.0, step=1.0)
    max_alt = st.number_input("Altitud máxima (°)", min_value=1.0, max_value=90.0, value=85.0, step=1.0)

    st.subheader("Campo Gaia")
    radius_deg = st.number_input("Radio del campo (°)", min_value=0.05, max_value=2.0, value=1.0, step=0.05)
    mag_limit = st.number_input("Magnitud límite (G)", min_value=1.0, max_value=21.0, value=15.0, step=0.5)

    submitted = st.form_submit_button("Calcular", use_container_width=True)

sound_enabled = st.sidebar.checkbox("Activar aviso sonoro en bloqueos", value=True)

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
    if not (min_alt <= park_alt <= max_alt):
        input_errors.append("La altitud de reposo debe estar dentro de los límites de altura.")

    utc = None
    try:
        tz = ZoneInfo(zone.strip())
        local_dt = datetime.combine(day, hour, tzinfo=tz)
        utc = local_dt.astimezone(timezone.utc)
    except ZoneInfoNotFoundError:
        input_errors.append(f"Zona horaria no reconocida: '{zone}'. Ejemplo: America/Guayaquil.")
    except Exception as exc:
        input_errors.append(f"Fecha u hora inválida: {exc}")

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
            "park_alt": float(park_alt),
            "park_az": 0.0 if park_az == 360.0 else float(park_az),
            "min_alt": float(min_alt),
            "max_alt": float(max_alt),
            "radius_deg": float(radius_deg),
            "mag_limit": float(mag_limit),
        }
        st.session_state["config"] = cfg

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
                errs = astro_mod.validate(res, cfg["min_alt"], cfg["max_alt"])
                st.session_state["result"] = res
                st.session_state["astro_errors"] = errs
            except Exception as exc:
                st.error(f"Error al ejecutar astro.py: {exc}")
                trigger_warning_audio(autoplay=True)

tab_estado, tab_tray, tab_campo, tab_seg, tab_ciencia = st.tabs(
    ["Estado", "Trayectoria", "Campo Gaia", "Seguimiento", "Ciencia"]
)

cfg = st.session_state.get("config")
result = st.session_state.get("result")
astro_errors = st.session_state.get("astro_errors", [])

with tab_estado:
    if cfg is None:
        st.info("Configura los parámetros en la barra lateral y pulsa **Calcular**.")
    else:
        st.caption(
            f"Instante UTC: **{cfg['utc'].strftime('%Y-%m-%d %H:%M:%S UTC')}** | "
            f"Observatorio: ({cfg['lat']:.4f}°, {cfg['lon']:.4f}°, {cfg['height_m']:.0f} m) | "
            f"Objetivo ICRS: RA {cfg['ra_deg']:.4f}°, Dec {cfg['dec_deg']:.4f}°"
        )
        if not MODULES["astro"]:
            st.warning(
                "Configuración guardada, pero `astro.py` aún está pendiente de integración en `main`."
            )
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("RA", f"{cfg['ra_deg']:.2f}°")
            c2.metric("Dec", f"{cfg['dec_deg']:.2f}°")
            c3.metric("Alt. mínima", f"{cfg['min_alt']:.1f}°")
            c4.metric("Alt. máxima", f"{cfg['max_alt']:.1f}°")
        elif result is not None:
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Altitud", f"{result['alt_deg']:.2f}°")
            c2.metric("Azimut", f"{result['az_deg']:.2f}°")
            c3.metric("Ángulo horario (H)", f"{result['ha_h']:+.2f} h")
            c4.metric("LST", f"{result['lst_h']:.2f} h")

            if astro_errors:
                st.error("APUNTAMIENTO BLOQUEADO: " + "; ".join(astro_errors))
                trigger_warning_audio(autoplay=submitted)
            else:
                st.success(
                    "APUNTAMIENTO PERMITIDO: el objetivo cumple los límites de altitud y ángulo horario."
                )

with tab_tray:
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
        path = motion_mod.trajectory(
            cfg["park_alt"],
            cfg["park_az"],
            result["alt_deg"],
            result["az_deg"],
            n=101,
        )
        path_errors = motion_mod.check_path(path, cfg["min_alt"], cfg["max_alt"])

        if path_errors:
            st.error("TRAYECTORIA BLOQUEADA: " + "; ".join(path_errors))
            trigger_warning_audio(autoplay=submitted)
            fig = plots_mod.sky_path(path, cfg["min_alt"], cfg["max_alt"], allowed=False)
            st.plotly_chart(fig, use_container_width=True)
        else:
            progreso = st.slider(
                "Progreso del apuntamiento (%)",
                min_value=0,
                max_value=100,
                value=st.session_state.get("slew_progress", 0),
                step=1,
                key="slew_progress",
            )
            idx = round((progreso / 100) * (len(path) - 1))
            punto = path.iloc[idx]

            c1, c2, c3 = st.columns(3)
            c1.metric("Avance", f"{progreso} %")
            c2.metric("Altitud actual", f"{punto['alt_deg']:.2f}°")
            c3.metric("Azimut actual", f"{punto['az_deg']:.2f}°")

            fig = plots_mod.sky_path(
                path,
                cfg["min_alt"],
                cfg["max_alt"],
                allowed=True,
                current_idx=idx,
            )
            st.plotly_chart(fig, use_container_width=True)

with tab_campo:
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

        if st.button("Cargar campo Gaia DR3", use_container_width=False):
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
            fig = plots_mod.star_field(
                gaia_df,
                cfg["ra_deg"],
                cfg["dec_deg"],
                cfg["radius_deg"],
                mag_limit=cfg["mag_limit"],
            )
            st.plotly_chart(fig, use_container_width=True)
            with st.expander("Ver fuentes del campo (top 20 más brillantes)"):
                if "phot_g_mean_mag" in gaia_df.columns:
                    st.dataframe(gaia_df.sort_values("phot_g_mean_mag").head(20), use_container_width=True)
                else:
                    st.dataframe(gaia_df.head(20), use_container_width=True)

with tab_seg:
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

        if st.button("Simular seguimiento"):
            try:
                track_df = motion_mod.track_target(
                    cfg["lat"],
                    cfg["lon"],
                    cfg["height_m"],
                    cfg["utc"],
                    cfg["ra_deg"],
                    cfg["dec_deg"],
                    cfg["min_alt"],
                    cfg["max_alt"],
                    duration_min=int(duration_min),
                    step_min=int(step_min),
                )
                st.session_state["track_df"] = track_df
            except Exception as exc:
                st.error(f"Error al simular seguimiento: {exc}")
                trigger_warning_audio(autoplay=True)

        track_df = st.session_state.get("track_df")
        if track_df is None:
            st.info("Pulsa **Simular seguimiento** para evaluar la evolución temporal del objetivo.")
        else:
            blocked = track_df.loc[~track_df["allowed"]]
            if blocked.empty:
                st.success("Seguimiento permitido durante toda la ventana seleccionada.")
            else:
                first_bad = blocked.iloc[0]
                st.warning(
                    f"Primer bloqueo a los **{int(first_bad['minute'])} min** "
                    f"({first_bad['time'].strftime('%H:%M UTC')}): {first_bad['reason']}"
                )
            fig = plots_mod.tracking_plot(track_df, cfg["min_alt"], cfg["max_alt"])
            st.plotly_chart(fig, use_container_width=True)
            with st.expander("Tabla de muestras de seguimiento"):
                st.dataframe(track_df, use_container_width=True)

with tab_ciencia:
    st.subheader("Base astronómica y alcance de la simulación")
    st.markdown(
        """
        **STELLARIS** modela el apuntamiento y seguimiento de una **montura altazimutal idealizada**
        con fines formativos. No envía comandos a telescopios reales ni modela errores mecánicos,
        refracción atmosférica avanzada o guiado fino.
        """
    )

    st.markdown("#### 1. Tiempo y ángulo horario")
    st.markdown(
        "La fecha y hora local se convierten a **UTC** usando la zona horaria IANA. A partir de la "
        "longitud del observatorio se obtiene el **Tiempo Sidéreo Local (LST)** y el **ángulo horario** "
        "del objetivo:"
    )
    st.latex(r"H = \mathrm{LST} - \alpha")
    st.markdown(
        r"El rango seguro de operación restringe el seguimiento a $|H| \le 4\text{ h}$ para evitar "
        "posiciones alejadas del meridiano y simular límites operativos."
    )

    st.markdown("#### 2. Coordenadas horizontales y límites de seguridad")
    st.markdown(
        r"Las coordenadas ecuatoriales $(\alpha, \delta)$ en ICRS se transforman a coordenadas "
        r"horizontales locales $(\text{Alt}, \text{Az})$. Para aprobar el apuntamiento y cada punto "
        "de la trayectoria se exige:"
    )
    st.latex(r"h_{\min} \le \mathrm{Alt} \le h_{\max}")
    st.markdown(
        "Esto evita apuntar demasiado cerca del horizonte (alta masa de aire y obstáculos) o "
        "alrededor del cenit (zona ciega de una montura altazimutal)."
    )

    st.markdown("#### 3. Trayectoria en cielo")
    st.markdown(
        r"El desplazamiento desde la posición de reposo $(\text{Alt}_0, \text{Az}_0)$ hasta el objetivo "
        "interpola la altitud de forma lineal y toma el **camino angular más corto en azimut**, "
        r"manejando el cruce continuo por $0^\circ / 360^\circ$."
    )

    st.markdown("#### 4. Proyección gnomónica del campo estelar (Gaia DR3)")
    st.markdown(
        r"Las estrellas del catálogo alrededor de $(\alpha_0, \delta_0)$ se proyectan sobre el plano "
        "tangente a la esfera celeste con escala 1:1 (Este a la izquierda, Norte arriba). El tamaño de "
        r"cada punto refleja su magnitud aparente $G$ y el tono asignado a partir de $BP - RP$ es solo "
        "una **referencia aproximada de color** (no representa una temperatura efectiva exacta)."
    )