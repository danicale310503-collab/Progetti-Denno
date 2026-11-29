"""Grafici Plotly per VOD Studio (palette antracite / grigio / accento)."""
from __future__ import annotations

from typing import Mapping

import plotly.graph_objects as go

from model import GENRES, ScenarioResult

ANTHRACITE = "#2B2F36"
GREY = "#9AA1AB"
GRID = "#ECEEF1"
ACCENT = "#2F9E8F"       # Strategia A
ACCENT_2 = "#D9822B"     # Strategia B
POSITIVE = "#2F9E8F"
WARNING = "#E3B341"
NEGATIVE = "#D1495B"

SERIES_COLORS = [ACCENT, ACCENT_2, "#5B6EE1", "#8E6BBF"]


def _color(i: int) -> str:
    return SERIES_COLORS[i % len(SERIES_COLORS)]


def _style(fig: go.Figure, height: int = 340, yformat: str | None = None,
           ytitle: str | None = None, xtitle: str | None = "Mese") -> go.Figure:
    fig.update_layout(
        height=height,
        margin=dict(l=8, r=8, t=36, b=8),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, Segoe UI, sans-serif", size=12, color=ANTHRACITE),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        hovermode="x unified",
    )
    fig.update_xaxes(title_text=xtitle, showgrid=False, linecolor=GRID, zeroline=False)
    fig.update_yaxes(title_text=ytitle, gridcolor=GRID, zeroline=False, tickformat=yformat)
    return fig


# --------------------------------------------------------------------------- #
def coherence_gauge(value: float, label: str, height: int = 210) -> go.Figure:
    """Indicatore semicircolare dell'indice di coerenza (0-100%)."""
    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=round(value * 100, 1),
            number=dict(suffix="%", font=dict(size=34, color=ANTHRACITE)),
            gauge=dict(
                axis=dict(range=[0, 100], tickwidth=1, tickcolor=GREY),
                bar=dict(color=ANTHRACITE, thickness=0.25),
                bgcolor="white",
                borderwidth=0,
                steps=[
                    dict(range=[0, 45], color="#F3D5D9"),
                    dict(range=[45, 75], color="#F6EBC8"),
                    dict(range=[75, 100], color="#CFE9E5"),
                ],
            ),
        )
    )
    fig.update_layout(
        height=height,
        margin=dict(l=20, r=20, t=20, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, Segoe UI, sans-serif", color=ANTHRACITE),
    )
    return fig


def genre_comparison(demand: Mapping[str, float],
                     catalogs: Mapping[str, Mapping[str, float]]) -> go.Figure:
    """Barre affiancate: domanda del pubblico vs composizione del catalogo."""
    fig = go.Figure()
    fig.add_trace(
        go.Bar(name="Domanda del pubblico", x=GENRES,
               y=[demand.get(g, 0) * 100 for g in GENRES],
               marker_color=ANTHRACITE, hovertemplate="%{y:.0f}%")
    )
    for i, (name, cat) in enumerate(catalogs.items()):
        fig.add_trace(
            go.Bar(name=f"Catalogo – {name}", x=GENRES,
                   y=[cat.get(g, 0) * 100 for g in GENRES],
                   marker_color=_color(i), hovertemplate="%{y:.0f}%")
        )
    fig.update_layout(barmode="group", bargap=0.25)
    _style(fig, height=340, ytitle="Quota (%)", xtitle=None)
    fig.update_layout(hovermode="closest")
    return fig


def _line_chart(results: Mapping[str, ScenarioResult], column: str,
                yformat: str, ytitle: str, scale: float = 1.0,
                hover: str = "%{y:,.0f}") -> go.Figure:
    fig = go.Figure()
    for i, (name, r) in enumerate(results.items()):
        fig.add_trace(
            go.Scatter(x=r.df["month"], y=r.df[column] * scale, mode="lines", name=name,
                       line=dict(color=_color(i), width=2.5), hovertemplate=hover)
        )
    return _style(fig, yformat=yformat, ytitle=ytitle)


def users_chart(results: Mapping[str, ScenarioResult]) -> go.Figure:
    return _line_chart(results, "users_end", ",.0f", "Abbonati")


def churn_chart(results: Mapping[str, ScenarioResult]) -> go.Figure:
    return _line_chart(results, "churn", ".1f", "Churn mensile (%)", scale=100,
                       hover="%{y:.2f}%")


def revenue_cost_chart(results: Mapping[str, ScenarioResult]) -> go.Figure:
    """Ricavi (linea continua) e costi totali (tratteggiata) per strategia."""
    fig = go.Figure()
    for i, (name, r) in enumerate(results.items()):
        fig.add_trace(
            go.Scatter(x=r.df["month"], y=r.df["revenue"], mode="lines",
                       name=f"{name} – Ricavi", line=dict(color=_color(i), width=2.5),
                       hovertemplate="%{y:,.0f} €")
        )
        fig.add_trace(
            go.Scatter(x=r.df["month"], y=r.df["cost_total"], mode="lines",
                       name=f"{name} – Costi", line=dict(color=_color(i), width=2, dash="dash"),
                       hovertemplate="%{y:,.0f} €")
        )
    return _style(fig, ytitle="€ / mese", yformat=",.0f")


def ebitda_chart(results: Mapping[str, ScenarioResult]) -> go.Figure:
    fig = _line_chart(results, "ebitda", ",.0f", "EBITDA (€ / mese)", hover="%{y:,.0f} €")
    fig.add_hline(y=0, line_color=GREY, line_width=1)
    return fig


def cost_breakdown_chart(result: ScenarioResult) -> go.Figure:
    """Composizione dei costi mensili di una strategia (barre impilate)."""
    parts = [
        ("cost_original", "Produzioni originali", ANTHRACITE),
        ("cost_licenses", "Licenze", "#5A6270"),
        ("cost_delivery", "Erogazione (CDN/infra)", GREY),
        ("cost_cac", "Acquisizione (CAC)", ACCENT),
        ("cost_fixed", "Costi fissi", "#D3D7DD"),
    ]
    fig = go.Figure()
    for col, label, color in parts:
        fig.add_trace(
            go.Bar(x=result.df["month"], y=result.df[col], name=label,
                   marker_color=color, hovertemplate="%{y:,.0f} €")
        )
    fig.update_layout(barmode="stack", bargap=0.15)
    return _style(fig, ytitle="€ / mese", yformat=",.0f")
