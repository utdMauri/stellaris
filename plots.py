import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots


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
        title="Mapa polar de apuntamiento (montura altazimutal idealizada)",
        template="plotly_dark",
        polar=dict(
            radialaxis=dict(
                range=[0, 90],
                tickvals=[0, 30, 60, 90],
                ticktext=["90°", "60°", "30°", "0°"],
                angle=45,
            ),
            angularaxis=dict(
                rotation=90,
                direction="clockwise",
                tickvals=[0, 90, 180, 270],
                ticktext=["N (0°)", "E (90°)", "S (180°)", "O (270°)"],
            ),
        ),
        legend=dict(orientation="h", yanchor="bottom", y=-0.22, xanchor="center", x=0.5),
    )

    return fig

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
                        "Gaia %{customdata[0]}<br>"
                        "G = %{customdata[1]:.2f}<br>"
                        "BP − RP = %{customdata[2]:.2f}<br>"
                        "x = %{x:.3f}°, y = %{y:.3f}°<extra></extra>"
                    ),
                )
            )

        if has_neutral:
            s_neu = s.loc[~has_color]
            custom_neu = pd.DataFrame(
                {
                    "source_id": s_neu["source_id"].astype(str).to_numpy(),
                    "g": m[~has_color],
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
                        "Gaia %{customdata[0]}<br>"
                        "G = %{customdata[1]:.2f}<br>"
                        "BP − RP = N/D<br>"
                        "x = %{x:.3f}°, y = %{y:.3f}°<extra></extra>"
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
            f"Campo estelar (Gaia DR3) — Radio: {radius_deg:g}°{mag_txt} "
            f"| Fuentes: {len(s)}"
        ),
        template="plotly_dark",
        showlegend=has_neutral,
        legend=dict(orientation="h", yanchor="top", y=-0.24, xanchor="center", x=0.5),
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

    return fig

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
        return fig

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
        legend=dict(orientation="h", yanchor="bottom", y=-0.22, xanchor="center", x=0.5),
    )

    return fig