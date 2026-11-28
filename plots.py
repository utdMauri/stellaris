import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from telescope import format_ra, format_dec

# Paleta compartida con la interfaz de STELLARIS.
_FONDO = "#080D19"
_CIELO = "#0B1427"
_TEXTO = "#EAF0FF"
_TEXTO_SUAVE = "#AAB9D6"
_LAVANDA = "#B7A6F6"
_REJILLA = "rgba(157,181,219,0.12)"

_ETIQUETA = dict(
    bgcolor="#142036",
    bordercolor=_LAVANDA,
    font=dict(color=_TEXTO, size=13, family="Arial"),
    align="left",
)


def _tema_observatorio(fig, altura=None, margen=None):
    """Aplica el tema visual sin modificar los datos de la figura."""
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor=_FONDO,
        plot_bgcolor=_FONDO,
        font=dict(color=_TEXTO, family="Arial, sans-serif"),
        title=dict(x=0.025, xanchor="left", font=dict(size=19, color=_TEXTO)),
        legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(color=_TEXTO_SUAVE)),
        hoverlabel=_ETIQUETA,
    )
    if altura is not None:
        fig.update_layout(height=altura)
    if margen is not None:
        fig.update_layout(margin=margen)
    return fig



def sky_path(
    path: pd.DataFrame,
    min_alt: float,
    max_alt: float,
    allowed: bool = True,
    current_idx: int | None = None,
) -> go.Figure:
    """Construye el mapa polar altazimutal de la trayectoria de apuntamiento."""
    fig = go.Figure()

    theta_circle = np.linspace(0.0, 360.0, 361)

    # Círculo de límite mínimo de altitud
    fig.add_trace(
        go.Scatterpolar(
            r=np.full_like(theta_circle, 90.0 - float(min_alt)),
            theta=theta_circle,
            mode="lines",
            name=f"Límite mín. ({min_alt:g}°)",
            line=dict(color="#F59E0B", dash="dash", width=1.5),
            hoverinfo="skip",
        )
    )

    # Círculo de límite máximo de altitud (zona cercana al cenit)
    fig.add_trace(
        go.Scatterpolar(
            r=np.full_like(theta_circle, 90.0 - float(max_alt)),
            theta=theta_circle,
            mode="lines",
            name=f"Límite máx. ({max_alt:g}°)",
            line=dict(color="#EF4444", dash="dot", width=1.5),
            hoverinfo="skip",
        )
    )

    if not path.empty:
        r_path = 90.0 - path["alt_deg"].to_numpy()
        az_path = path["az_deg"].to_numpy()
        alt_path = path["alt_deg"].to_numpy()

        # Curva de trayectoria
        fig.add_trace(
            go.Scatterpolar(
                r=r_path,
                theta=az_path,
                mode="lines",
                name="Trayectoria" if allowed else "Propuesta (no permitida)",
                line=dict(
                    color="#38BDF8" if allowed else "#F87171",
                    width=3,
                    dash="solid" if allowed else "dash",
                ),
                customdata=np.column_stack([alt_path, az_path]),
                hovertemplate="Alt: %{customdata[0]:.2f}°<br>Az: %{customdata[1]:.2f}°<extra></extra>",
            )
        )

        # Marcador de inicio (reposo)
        fig.add_trace(
            go.Scatterpolar(
                r=[r_path[0]],
                theta=[az_path[0]],
                mode="markers",
                name="Reposo (inicio)",
                marker=dict(size=10, color="#22C55E", symbol="circle"),
                customdata=[[alt_path[0], az_path[0]]],
                hovertemplate="<b>Reposo</b><br>Alt: %{customdata[0]:.2f}°<br>Az: %{customdata[1]:.2f}°<extra></extra>",
            )
        )

        # Marcador de destino (objetivo)
        fig.add_trace(
            go.Scatterpolar(
                r=[r_path[-1]],
                theta=[az_path[-1]],
                mode="markers",
                name="Objetivo (final)",
                marker=dict(
                    size=12,
                    color="#FACC15" if allowed else "#EF4444",
                    symbol="star",
                ),
                customdata=[[alt_path[-1], az_path[-1]]],
                hovertemplate="<b>Objetivo</b><br>Alt: %{customdata[0]:.2f}°<br>Az: %{customdata[1]:.2f}°<extra></extra>",
            )
        )

        # Marcador opcional para el slider de progreso
        if current_idx is not None and 0 <= current_idx < len(path):
            fig.add_trace(
                go.Scatterpolar(
                    r=[r_path[current_idx]],
                    theta=[az_path[current_idx]],
                    mode="markers",
                    name="Posición actual",
                    marker=dict(
                        size=11,
                        color="#FFFFFF",
                        symbol="diamond",
                        line=dict(color="#38BDF8", width=2),
                    ),
                    customdata=[[alt_path[current_idx], az_path[current_idx]]],
                    hovertemplate="<b>Actual</b><br>Alt: %{customdata[0]:.2f}°<br>Az: %{customdata[1]:.2f}°<extra></extra>",
                )
            )

    fig.update_layout(
        title="Trayectoria ecuatorial proyectada sobre el cielo local",
        template="plotly_dark",
        polar=dict(
            bgcolor=_CIELO,
            radialaxis=dict(
                range=[0, 90],
                tickvals=[0, 30, 60, 90],
                ticktext=["90°", "60°", "30°", "0°"],
                angle=45,
                gridcolor=_REJILLA,
                linecolor="#30425E",
                tickfont=dict(color=_TEXTO_SUAVE),
            ),
            angularaxis=dict(
                rotation=90,
                direction="clockwise",
                tickvals=[0, 90, 180, 270],
                ticktext=["N (0°)", "E (90°)", "S (180°)", "O (270°)"],
                gridcolor=_REJILLA,
                linecolor="#30425E",
                tickfont=dict(color=_TEXTO_SUAVE),
            ),
        ),
        legend=dict(orientation="h", yanchor="top", y=-0.12, xanchor="center", x=0.5),
    )

    return _tema_observatorio(fig, altura=560, margen=dict(l=45, r=45, t=75, b=100))

def project(
    df: pd.DataFrame, ra_deg: float, dec_deg: float, radius_deg: float
) -> pd.DataFrame:
    """Proyecta coordenadas ecuatoriales (RA, Dec) al plano tangente (proyección gnomónica)."""
    radius_deg = float(radius_deg)
    if not np.isfinite(radius_deg) or not (0.0 < radius_deg < 90.0):
        raise ValueError("radius_deg debe ser finito y estar en (0, 90).")

    if df.empty:
        out = df.copy()
        out["x"] = pd.Series(dtype=float)
        out["y"] = pd.Series(dtype=float)
        return out

    a = np.deg2rad(df["ra"].to_numpy(dtype=float))
    d = np.deg2rad(df["dec"].to_numpy(dtype=float))
    a0, d0 = np.deg2rad([float(ra_deg), float(dec_deg)])
    da = a - a0

    den = np.sin(d0) * np.sin(d) + np.cos(d0) * np.cos(d) * np.cos(da)
    front = den > 0.0

    x = np.full_like(den, np.nan)
    y = np.full_like(den, np.nan)
    x[front] = (np.cos(d[front]) * np.sin(da[front])) / den[front]
    y[front] = (
        np.cos(d0) * np.sin(d[front])
        - np.sin(d0) * np.cos(d[front]) * np.cos(da[front])
    ) / den[front]

    limit = np.tan(np.deg2rad(radius_deg))
    mask = front & ((x * x + y * y) <= (limit * limit))

    out = df.loc[mask].copy()
    out["x"] = np.rad2deg(x[mask])
    out["y"] = np.rad2deg(y[mask])
    return out


def star_field(
    df: pd.DataFrame,
    ra_deg: float,
    dec_deg: float,
    radius_deg: float,
    mag_limit: float | None = None,
) -> go.Figure:
    """Grafica el campo estelar proyectado con escala angular, FOV, retícula y color aproximado por BP-RP."""
    s = project(df, ra_deg, dec_deg, radius_deg)
    r = float(np.rad2deg(np.tan(np.deg2rad(float(radius_deg)))))
    pad = r * 1.08

    fig = go.Figure()
    has_neutral = False

    if not s.empty:
        m = pd.to_numeric(s["phot_g_mean_mag"], errors="coerce").to_numpy()
        size = np.where(
            np.isfinite(m),
            np.clip(12.0 * (10.0 ** (-0.12 * (m - 6.0))), 2.0, 18.0),
            4.0,
        )

        if "bp_rp" in s.columns:
            bp_rp = pd.to_numeric(s["bp_rp"], errors="coerce").to_numpy()
        else:
            bp_rp = np.full(len(s), np.nan)

        has_color = np.isfinite(bp_rp)
        has_neutral = bool((~has_color).any())

        # Escala aproximada azul -> blanco -> naranja -> rojo (no representa temperatura exacta)
        bprp_scale = [
            [0.00, "#60A5FA"],
            [0.25, "#DCEBFF"],
            [0.45, "#FFFBEB"],
            [0.70, "#FDBA74"],
            [1.00, "#F87171"],
        ]

        if has_color.any():
            s_col = s.loc[has_color]
            custom_col = pd.DataFrame(
                {
                    "source_id": s_col["source_id"].astype(str).to_numpy(),
                    "g": m[has_color],
                    "bp_rp": bp_rp[has_color],
                    "ra": s_col["ra"].map(format_ra).to_numpy(),
                    "dec": s_col["dec"].map(format_dec).to_numpy(),
                }
            )
            fig.add_trace(
                go.Scatter(
                    x=s_col["x"],
                    y=s_col["y"],
                    mode="markers",
                    name="Fuentes con BP-RP",
                    marker=dict(
                        size=size[has_color],
                        color=bp_rp[has_color],
                        colorscale=bprp_scale,
                        cmin=-0.2,
                        cmax=2.6,
                        opacity=0.92,
                        colorbar=dict(
                            title="BP − RP<br>(color aprox.)",
                            thickness=14,
                        ),
                    ),
                    customdata=custom_col,
                    hovertemplate=(
                        "<b>GAIA DR3 · Fuente estelar</b><br>"
                        "ID: %{customdata[0]}<br>"
                        "──────────────<br>"
                        "Magnitud G: %{customdata[1]:.2f} mag<br>"
                        "Índice BP − RP: %{customdata[2]:.2f} mag<br>"
                        "RA: %{customdata[3]}<br>"
                        "Dec: %{customdata[4]}<br>"
                        "Plano tangente: %{x:.3f}°, %{y:.3f}°<extra></extra>"
                    ),
                )
            )

        if has_neutral:
            s_neu = s.loc[~has_color]
            custom_neu = pd.DataFrame(
                {
                    "source_id": s_neu["source_id"].astype(str).to_numpy(),
                    "g": m[~has_color],
                    "ra": s_neu["ra"].map(format_ra).to_numpy(),
                    "dec": s_neu["dec"].map(format_dec).to_numpy(),
                }
            )
            fig.add_trace(
                go.Scatter(
                    x=s_neu["x"],
                    y=s_neu["y"],
                    mode="markers",
                    name="Sin BP-RP (neutro)",
                    marker=dict(size=size[~has_color], color="#CBD5E1", opacity=0.85),
                    customdata=custom_neu,
                    hovertemplate=(
                        "<b>GAIA DR3 · Fuente estelar</b><br>"
                        "ID: %{customdata[0]}<br>"
                        "──────────────<br>"
                        "Magnitud G: %{customdata[1]:.2f} mag<br>"
                        "Índice BP − RP: no disponible<br>"
                        "RA: %{customdata[2]}<br>"
                        "Dec: %{customdata[3]}<br>"
                        "Plano tangente: %{x:.3f}°, %{y:.3f}°<extra></extra>"
                    ),
                )
            )
    else:
        fig.add_annotation(
            x=0,
            y=0,
            text="Sin fuentes en el campo seleccionado",
            showarrow=False,
            font=dict(color="#94A3B8", size=14),
        )

    # Círculo del campo visual (FOV)
    fig.add_shape(
        type="circle",
        x0=-r,
        x1=r,
        y0=-r,
        y1=r,
        line=dict(color="#67E8F9", width=1.5),
    )

    # Retícula central
    tick = r * 0.06
    fig.add_shape(
        type="line", x0=-tick, x1=tick, y0=0, y1=0, line=dict(color="#67E8F9", width=1)
    )
    fig.add_shape(
        type="line", x0=0, x1=0, y0=-tick, y1=tick, line=dict(color="#67E8F9", width=1)
    )

    mag_txt = f" | G ≤ {mag_limit:g}" if mag_limit is not None else ""
    fig.update_layout(
        title=(
            "<b>Campo estelar · Gaia DR3</b><br>"
            f"<sup>Radio: {radius_deg:g}°{mag_txt} | Fuentes: {len(s)}</sup>"
        ),
        template="plotly_dark",
        showlegend=has_neutral,
        legend=dict(orientation="h", yanchor="top", y=-0.15, xanchor="center", x=0.5),
        margin=dict(l=60, r=40, t=65, b=110),
    )
    fig.update_xaxes(
        range=[pad, -pad],
        title="Este (grados en plano tangente)",
        zeroline=False,
        showgrid=True,
        gridcolor="rgba(148,163,184,0.15)",
    )
    fig.update_yaxes(
        range=[-pad, pad],
        scaleanchor="x",
        scaleratio=1,
        title="Norte (grados en plano tangente)",
        zeroline=False,
        showgrid=True,
        gridcolor="rgba(148,163,184,0.15)",
    )

    return estilo_cielo(fig)

def tracking_plot(
    track: pd.DataFrame,
    min_alt: float,
    max_alt: float,
    max_ha: float = 4.0,
) -> go.Figure:
    """Grafica la evolución temporal de altitud y ángulo horario con sus límites."""
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.10,
        subplot_titles=("Altitud (°)", "Ángulo horario H (h)"),
    )

    if track.empty:
        fig.update_layout(title="Seguimiento temporal (sin datos)", template="plotly_dark")
        return _tema_observatorio(fig, altura=560)

    allowed_mask = track["allowed"].astype(bool)
    blocked = track.loc[~allowed_mask]

    # Curvas continuas
    fig.add_trace(
        go.Scatter(
            x=track["time"],
            y=track["alt_deg"],
            mode="lines+markers",
            name="Altitud",
            line=dict(color="#38BDF8", width=2),
            marker=dict(
                size=6,
                color=np.where(allowed_mask, "#22C55E", "#EF4444"),
            ),
            customdata=track["reason"],
            hovertemplate="UTC: %{x}<br>Alt: %{y:.2f}°<br>%{customdata}<extra></extra>",
        ),
        row=1,
        col=1,
    )

    fig.add_trace(
        go.Scatter(
            x=track["time"],
            y=track["ha_h"],
            mode="lines+markers",
            name="Ángulo horario (H)",
            line=dict(color="#A78BFA", width=2),
            marker=dict(
                size=6,
                color=np.where(allowed_mask, "#22C55E", "#EF4444"),
            ),
            customdata=track["reason"],
            hovertemplate="UTC: %{x}<br>H: %{y:.2f} h<br>%{customdata}<extra></extra>",
        ),
        row=2,
        col=1,
    )

    # Líneas de restricción
    fig.add_hline(y=min_alt, line_dash="dash", line_color="#F59E0B", row=1, col=1)
    fig.add_hline(y=max_alt, line_dash="dash", line_color="#EF4444", row=1, col=1)
    fig.add_hline(y=max_ha, line_dash="dash", line_color="#EF4444", row=2, col=1)
    fig.add_hline(y=-max_ha, line_dash="dash", line_color="#EF4444", row=2, col=1)

    # Resaltar la primera muestra fuera de límites
    if not blocked.empty:
        first = blocked.iloc[0]
        fig.add_trace(
            go.Scatter(
                x=[first["time"]],
                y=[first["alt_deg"]],
                mode="markers",
                name="Primera muestra bloqueada",
                marker=dict(size=13, color="#EF4444", symbol="x"),
                customdata=[first["reason"]],
                hovertemplate="<b>Primera salida de límites</b><br>UTC: %{x}<br>Alt: %{y:.2f}°<br>%{customdata}<extra></extra>",
            ),
            row=1,
            col=1,
        )
        fig.add_trace(
            go.Scatter(
                x=[first["time"]],
                y=[first["ha_h"]],
                mode="markers",
                showlegend=False,
                marker=dict(size=13, color="#EF4444", symbol="x"),
                customdata=[first["reason"]],
                hovertemplate="<b>Primera salida de límites</b><br>UTC: %{x}<br>H: %{y:.2f} h<br>%{customdata}<extra></extra>",
            ),
            row=2,
            col=1,
        )

    fig.update_yaxes(title_text="Altitud (°)", row=1, col=1)
    fig.update_yaxes(title_text="H (horas)", row=2, col=1)
    fig.update_xaxes(title_text="Tiempo (UTC)", row=2, col=1)
    fig.update_layout(
        title="Seguimiento temporal del objetivo (muestreo discreto)",
        template="plotly_dark",
        legend=dict(orientation="h", yanchor="top", y=-0.16, xanchor="center", x=0.5),
    )

    fig.update_xaxes(gridcolor=_REJILLA, zeroline=False, tickfont=dict(color=_TEXTO_SUAVE))
    fig.update_yaxes(gridcolor=_REJILLA, zeroline=False, tickfont=dict(color=_TEXTO_SUAVE))
    fig.update_annotations(font=dict(color=_TEXTO, size=13))
    return _tema_observatorio(fig, altura=590, margen=dict(l=65, r=35, t=95, b=100))


def estilo_cielo(fig):
    """Mejora la presentación del campo sin cambiar sus fuentes ni proyección.

    El brillo de los marcadores es una representación visual, no una
    simulación óptica. El halo se dibuja en el propio marcador, por lo que
    los grupos de fuentes conservan exactamente sus trazas originales.
    """
    colores = [
        [0.0, "#9DC9FF"],
        [0.30, "#DCEAFF"],
        [0.50, "#FFFAEF"],
        [0.76, "#FFD3A1"],
        [1.0, "#FF9C85"],
    ]

    for tr in tuple(fig.data):
        if tr.type not in ("scatter", "scattergl"):
            continue
        if "markers" not in (tr.mode or "") or tr.x is None or tr.y is None:
            continue

        x = np.asarray(tr.x)
        y = np.asarray(tr.y)
        if len(x) == 0:
            continue

        raw = tr.marker.size if tr.marker.size is not None else 3
        original = np.broadcast_to(np.asarray(raw, dtype=float), (len(x),))
        original = np.nan_to_num(original, nan=3, posinf=18, neginf=2)
        s = np.clip(original * 0.46, 1.3, 7)

        # El halo es un borde translúcido del propio marcador. Así no
        # aparecen trazas decorativas que puedan confundirse con fuentes.
        bright = np.argsort(s)[-min(30, len(x)):]
        bright = bright[s[bright] >= 3.5]
        glow = np.zeros(len(x), dtype=bool)
        glow[bright] = True
        halo_width = np.where(glow, np.minimum(s * 0.85, 5.5), 0.0)

        tr.marker.update(
            size=s,
            sizemode="diameter",
            sizeref=1,
            sizemin=0,
            symbol="circle",
            line=dict(width=halo_width, color="rgba(176,203,255,0.14)"),
            opacity=0.95,
        )
        # El degradado radial aclara el centro de las fuentes brillantes
        # sin alterar el color BP-RP de referencia ni su escala.
        if tr.type == "scatter" and glow.any():
            tr.marker.gradient.update(
                type=np.where(glow, "radial", "none").tolist(),
                color="#F5F7FF",
            )
        tr.hoverlabel.update(_ETIQUETA)

        color = tr.marker.color
        if color is not None and np.asarray(color).dtype.kind in "fiu":
            tr.marker.colorscale = colores
            # Conservar la escala BP-RP original y su leyenda.
            tr.marker.colorbar.update(
                thickness=11,
                len=0.68,
                outlinewidth=0,
                tickfont=dict(color=_TEXTO_SUAVE, size=11),
                title=dict(font=dict(color=_TEXTO, size=12)),
            )
        else:
            tr.marker.color = "#E5ECFF"

    for shape in fig.layout.shapes:
        if shape.type == "circle":
            shape.line.update(color="#5978A4", width=1.2)
            shape.update(fillcolor="rgba(19,32,63,0.30)", layer="below")

    _tema_observatorio(
        fig,
        altura=690,
        margen=dict(l=50, r=70, t=80, b=95),
    )
    fig.update_layout(hovermode="closest")
    fig.update_xaxes(
        showgrid=False,
        zeroline=False,
        constrain="domain",
        tickfont=dict(color=_TEXTO_SUAVE),
    )
    fig.update_yaxes(
        showgrid=False,
        zeroline=False,
        scaleanchor="x",
        scaleratio=1,
        constrain="domain",
        tickfont=dict(color=_TEXTO_SUAVE),
    )
    return fig
