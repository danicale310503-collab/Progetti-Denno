"""
VOD Studio – Streaming Business Simulator
Avvio:  streamlit run app.py
"""
from __future__ import annotations

import html
import inspect
import math

import pandas as pd
import streamlit as st

import charts
from model import (
    GENRES,
    BehaviorParams,
    EconomicParams,
    coherence_index,
    coherence_label,
    compare,
    normalize,
)

st.set_page_config(
    page_title="Streaming Business Simulator",
    layout="wide",
    initial_sidebar_state="expanded",
)

# --------------------------------------------------------------------------- #
# Valori iniziali (esempi dell'enunciato)
# --------------------------------------------------------------------------- #
DEFAULT_AUDIENCE = {"Azione": 50, "Thriller": 25, "Fantascienza": 15, "Commedia": 10}
DEFAULT_A = {"Azione": 45, "Thriller": 30, "Fantascienza": 15, "Commedia": 10}
DEFAULT_B = {"Commedia": 45, "Animazione": 35, "Documentari": 20}

# --------------------------------------------------------------------------- #
# Stile (SaaS minimalista: antracite, bianco, grigio, accento teal)
# --------------------------------------------------------------------------- #
CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
html, body, [class*="css"], .stApp { font-family: 'Inter', 'Segoe UI', sans-serif; }
.stApp { background: #F6F7F9; }
.block-container { padding-top: 1.6rem; max-width: 1280px; }
#MainMenu, footer { visibility: hidden; }
[data-testid="stSidebar"] { background: #FFFFFF; border-right: 1px solid #E6E8EC; }

.hero { background: #23262C; color: #FFFFFF; border-radius: 18px; padding: 38px 42px; margin-bottom: 22px; }
.hero .kicker { color: #2F9E8F; font-size: 12px; font-weight: 600; letter-spacing: .16em; text-transform: uppercase; }
.hero h1 { color: #FFFFFF; font-size: 2.5rem; font-weight: 700; letter-spacing: -0.02em; margin: 8px 0 6px 0; padding: 0; }
.hero p { color: #AEB4BD; font-size: 1.05rem; margin: 0; }

button[data-baseweb="tab"] { font-weight: 600; font-size: 0.95rem; }

.sec-head { margin: 6px 0 14px 0; }
.sec-head .num { color: #2F9E8F; font-weight: 700; font-size: 13px; letter-spacing: .12em; }
.sec-head h2 { color: #23262C; font-size: 1.6rem; font-weight: 700; margin: 2px 0 4px 0; padding: 0; letter-spacing: -0.01em; }
.sec-head p { color: #6B7280; margin: 0; font-size: .95rem; }

.card { background: #FFFFFF; border: 1px solid #E6E8EC; border-radius: 14px; padding: 18px 20px; }
.kpi-card { background: #FFFFFF; border: 1px solid #E6E8EC; border-radius: 14px; padding: 16px 18px; height: 100%; }
.kpi-label { color: #6B7280; font-size: 12px; font-weight: 500; text-transform: uppercase; letter-spacing: .06em; }
.kpi-value { color: #23262C; font-size: 1.7rem; font-weight: 700; letter-spacing: -0.02em; margin-top: 4px; }
.kpi-sub { color: #8A919C; font-size: 12px; margin-top: 2px; }
.kpi-sub.pos { color: #2F9E8F; } .kpi-sub.neg { color: #D1495B; }

.scen-title { font-weight: 700; color: #23262C; font-size: 1.05rem; margin: 18px 0 10px 0; }
.dot { display:inline-block; width:10px; height:10px; border-radius:50%; margin-right:8px; }
.badge { display:inline-block; padding: 3px 10px; border-radius: 999px; font-size: 12px; font-weight: 600; }
.badge.pos { background:#DDF1EE; color:#1F7A6E; } .badge.mid { background:#F9EFCF; color:#8A6A0A; } .badge.neg { background:#F8DCE0; color:#A4283A; }
.chip { display:inline-block; background:#FFFFFF; border:1px solid #E1E4E9; color:#23262C; border-radius:999px; padding:4px 12px; margin:0 6px 6px 0; font-size:13px; font-weight:500; }
.note { color:#6B7280; font-size: 12.5px; line-height: 1.5; }
.disclaimer { background:#FFFFFF; border:1px solid #E6E8EC; border-left: 3px solid #2F9E8F; border-radius: 8px; padding: 10px 14px; color:#4B5563; font-size: 12.5px; }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


# --------------------------------------------------------------------------- #
# Helper di formattazione (stile italiano)
# --------------------------------------------------------------------------- #
def it_num(x: float, decimals: int = 0) -> str:
    s = f"{x:,.{decimals}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def eur(x: float, decimals: int = 0) -> str:
    sign = "-" if x < 0 else ""
    return f"{sign}€ {it_num(abs(x), decimals)}"


def eur_compact(x: float) -> str:
    sign = "-" if x < 0 else ""
    a = abs(x)
    if a >= 1e6:
        return f"{sign}€ {it_num(a / 1e6, 2)} M"
    if a >= 1e3:
        return f"{sign}€ {it_num(a / 1e3, 0)} k"
    return f"{sign}€ {it_num(a, 0)}"


def pct(x: float, decimals: int = 1) -> str:
    return "n/d" if x is None or math.isnan(x) else f"{it_num(x * 100, decimals)}%"


def tone_of(label: str) -> str:
    return {"Alta coerenza": "pos", "Coerenza parziale": "mid"}.get(label, "neg")


def signed(fn, delta: float) -> str:
    return ("+" if delta >= 0 else "−") + fn(abs(delta))


# --------------------------------------------------------------------------- #
# Helper UI
# --------------------------------------------------------------------------- #
_PLOTLY_HAS_WIDTH = "width" in inspect.signature(st.plotly_chart).parameters


def show(fig, key: str) -> None:
    if _PLOTLY_HAS_WIDTH:
        st.plotly_chart(fig, width="stretch", key=key)
    else:
        st.plotly_chart(fig, use_container_width=True, key=key)


def section_header(num: str, title: str, text: str) -> None:
    st.markdown(
        f'<div class="sec-head"><div class="num">{html.escape(num)}</div>'
        f"<h2>{html.escape(title)}</h2><p>{html.escape(text)}</p></div>",
        unsafe_allow_html=True,
    )


def kpi_card(label: str, value: str, sub: str = "", tone: str = "") -> str:
    sub_html = f'<div class="kpi-sub {tone}">{html.escape(sub)}</div>' if sub else ""
    return (
        f'<div class="kpi-card"><div class="kpi-label">{html.escape(label)}</div>'
        f'<div class="kpi-value">{html.escape(value)}</div>{sub_html}</div>'
    )


def kpi_row(cards: list[str]) -> None:
    cols = st.columns(len(cards))
    for col, card in zip(cols, cards):
        col.markdown(card, unsafe_allow_html=True)


def weight_editor(key: str, defaults: dict[str, int], help_text: str) -> dict[str, float] | None:
    """
    Selezione multipla dei generi + peso (0-100) per ciascuno.
    I pesi vengono normalizzati automaticamente a 100%.
    Restituisce i pesi grezzi dei generi selezionati (None se non valido).
    """
    selected = st.multiselect(
        "Generi",
        GENRES,
        default=[g for g in GENRES if g in defaults],
        key=f"{key}_sel",
        help=help_text,
    )
    raw: dict[str, float] = {}
    for g in selected:
        raw[g] = st.slider(g, 0, 100, defaults.get(g, 10), step=5, key=f"{key}_w_{g}")

    total = sum(raw.values())
    if total <= 0:
        st.warning("Seleziona almeno un genere e assegna un peso maggiore di zero.")
        return None
    shares = normalize(raw)
    summary = " · ".join(f"{g} {shares[g] * 100:.0f}%" for g in GENRES if shares[g] > 0)
    if total == 100:
        st.caption(f"Totale: 100% — {summary}")
    else:
        st.caption(f"Pesi inseriti: {total:g} → normalizzati automaticamente a 100% — {summary}")
    return raw


def reset_all() -> None:
    for k in list(st.session_state.keys()):
        del st.session_state[k]


# --------------------------------------------------------------------------- #
# Hero + navigazione
# --------------------------------------------------------------------------- #
st.markdown(
    '<div class="hero"><div class="kicker">VOD Studio</div>'
    "<h1>Streaming business simulator.</h1>"
    "<p>Build your platform. Understand your audience. Optimize your business.</p></div>",
    unsafe_allow_html=True,
)

tab1, tab2, tab3 = st.tabs(
    ["01 · Define your audience", "02 · Choose your productions", "03 · Financial analysis"]
)

audience: dict[str, float] | None = None
catalog_a: dict[str, float] | None = None
catalog_b: dict[str, float] | None = None
coh_a = coh_b = None
compare_on = True

# =========================================================================== #
# SEZIONE 01 – DEFINE YOUR AUDIENCE
# =========================================================================== #
with tab1:
    section_header(
        "SECTION 01",
        "Define your audience",
        "Quali generi apprezza il pubblico? I pesi rappresentano la distribuzione "
        "della domanda potenziale e vengono normalizzati al 100%.",
    )
    left, right = st.columns([1, 1], gap="large")
    with left:
        audience = weight_editor(
            "aud", DEFAULT_AUDIENCE, "Seleziona i generi più apprezzati dal pubblico."
        )
    with right:
        if audience:
            shares = normalize(audience)
            fig = charts.genre_comparison(shares, {})
            fig.update_layout(title=dict(text="Distribuzione della domanda", x=0, font=dict(size=14)))
            show(fig, "aud_chart")
    st.markdown(
        '<div class="note">Passo successivo: nella sezione 02 scegli come investire il budget '
        "delle produzioni originali e confrontalo con questa domanda.</div>",
        unsafe_allow_html=True,
    )

# =========================================================================== #
# SEZIONE 02 – CHOOSE YOUR PRODUCTIONS
# =========================================================================== #
with tab2:
    section_header(
        "SECTION 02",
        "Choose your productions",
        "Come distribuisci il budget delle produzioni originali? L'indice di coerenza "
        "confronta il tuo catalogo con la domanda del pubblico.",
    )
    if audience is None:
        st.info("Completa prima la sezione 01 – Define your audience.")
    else:
        demand = normalize(audience)
        chips = "".join(
            f'<span class="chip">{html.escape(g)} {demand[g] * 100:.0f}%</span>'
            for g in GENRES
            if demand[g] > 0
        )
        st.markdown(
            f'<div class="note" style="margin-bottom:6px">DOMANDA DEL PUBBLICO (sezione 01)</div>{chips}',
            unsafe_allow_html=True,
        )

        compare_on = st.checkbox(
            "Confronta due strategie (A e B)", value=True, key="compare_on",
            help="Le due strategie condividono domanda e parametri economici: cambia solo il catalogo.",
        )

        cols = st.columns(2 if compare_on else 1, gap="large")
        with cols[0]:
            st.markdown(
                f'<div class="scen-title"><span class="dot" style="background:{charts.ACCENT}"></span>Strategia A</div>',
                unsafe_allow_html=True,
            )
            catalog_a = weight_editor(
                "prodA", DEFAULT_A, "Generi in cui investire il budget delle produzioni originali."
            )
            if catalog_a:
                coh_a = coherence_index(demand, catalog_a)
                show(charts.coherence_gauge(coh_a, coherence_label(coh_a)), "gauge_a")
                lab = coherence_label(coh_a)
                st.markdown(f'<span class="badge {tone_of(lab)}">{lab}</span>', unsafe_allow_html=True)
        if compare_on:
            with cols[1]:
                st.markdown(
                    f'<div class="scen-title"><span class="dot" style="background:{charts.ACCENT_2}"></span>Strategia B</div>',
                    unsafe_allow_html=True,
                )
                catalog_b = weight_editor(
                    "prodB", DEFAULT_B, "Generi in cui investire il budget delle produzioni originali."
                )
                if catalog_b:
                    coh_b = coherence_index(demand, catalog_b)
                    show(charts.coherence_gauge(coh_b, coherence_label(coh_b)), "gauge_b")
                    lab = coherence_label(coh_b)
                    st.markdown(f'<span class="badge {tone_of(lab)}">{lab}</span>', unsafe_allow_html=True)

        # Confronto domanda vs catalogo (sempre visibile accanto alle scelte)
        cats = {}
        if catalog_a:
            cats["Strategia A"] = normalize(catalog_a)
        if catalog_b:
            cats["Strategia B"] = normalize(catalog_b)
        if cats:
            st.markdown('<div class="scen-title">Domanda vs catalogo</div>', unsafe_allow_html=True)
            show(charts.genre_comparison(demand, cats), "genre_cmp_tab2")

        st.markdown(
            '<div class="disclaimer"><b>Come leggere l\'indice.</b> M = 1 − ½ · Σ|P<sub>g</sub> − C<sub>g</sub>| '
            "confronta la distribuzione della domanda (P) con quella degli investimenti produttivi (C). "
            "È una semplificazione che misura l'<b>allineamento strategico</b>, "
            "non la qualità del catalogo.</div>",
            unsafe_allow_html=True,
        )

# =========================================================================== #
# SEZIONE 03 – FINANCIAL ANALYSIS
# =========================================================================== #
results = {}
econ = None
with tab3:
    section_header(
        "SECTION 03",
        "Financial analysis",
        "Proiezione su 36 mesi: utenti, ricavi, costi ed EBITDA. "
        "Gli effetti del catalogo dipendono dall'indice di coerenza.",
    )
    if audience is None or catalog_a is None or (compare_on and catalog_b is None):
        st.info("Completa le sezioni 01 e 02 per vedere l'analisi finanziaria.")
    else:
        # ---------------- Parametri ----------------
        with st.expander("Parametri economici", expanded=True):
            c1, c2, c3 = st.columns(3, gap="large")
            with c1:
                st.markdown("**Utenti e ricavi**")
                price = st.number_input("Prezzo mensile abbonamento (€)", 0.5, 100.0, 9.99, 0.5, key="p_price")
                initial_users = st.number_input("Utenti iniziali", 0, 50_000_000, 50_000, 1_000, key="p_init")
                base_new = st.number_input("Nuovi utenti/mese (condizioni normali)", 0, 5_000_000, 6_000, 500, key="p_new")
                base_churn = st.slider("Churn mensile di base (%)", 0.5, 15.0, 4.0, 0.1, key="p_churn")
            with c2:
                st.markdown("**Costi per utente**")
                cac = st.number_input("CAC – costo di acquisizione (€)", 0.0, 1_000.0, 25.0, 1.0, key="p_cac")
                delivery = st.number_input("Costo erogazione per utente (€/mese)", 0.0, 50.0, 1.20, 0.10, key="p_deliv")
                disc = st.slider("Tasso di sconto annuo per il CLV (%)", 0.0, 30.0, 10.0, 0.5, key="p_disc")
            with c3:
                st.markdown("**Budget mensili**")
                orig = st.number_input("Produzioni originali (€/mese)", 0, 50_000_000, 400_000, 10_000, key="p_orig")
                lic = st.number_input("Contenuti in licenza (€/mese)", 0, 50_000_000, 150_000, 10_000, key="p_lic")
                fixed = st.number_input("Costi fissi (€/mese)", 0, 50_000_000, 120_000, 10_000, key="p_fixed")

        with st.expander("Coefficienti comportamentali (ipotesi del modello)", expanded=False):
            b1, b2 = st.columns(2, gap="large")
            with b1:
                m_ref = st.slider(
                    "Coerenza neutra M_rif", 0.0, 1.0, 0.50, 0.05, key="b_ref",
                    help="Sotto questo livello il catalogo peggiora gli indicatori, sopra li migliora.",
                )
                a_sens = st.slider(
                    "Sensibilità acquisizione (a)", 0.0, 2.0, 1.0, 0.1, key="b_a",
                    help="Nuovi utenti = base × (1 + a × scarto di coerenza).",
                )
            with b2:
                b_sens = st.slider(
                    "Sensibilità churn (b)", 0.0, 1.5, 0.6, 0.05, key="b_b",
                    help="Churn = base × (1 − b × scarto di coerenza).",
                )
                lam = st.slider(
                    "Velocità di adeguamento (λ)", 0.02, 1.0, 0.15, 0.01, key="b_lam",
                    help="Quota mensile di scarto assorbita: valori bassi = effetti più graduali.",
                )

        econ = EconomicParams(
            price=float(price),
            initial_users=float(initial_users),
            base_new_users=float(base_new),
            base_churn=base_churn / 100.0,
            cac=float(cac),
            delivery_cost_per_user=float(delivery),
            original_budget=float(orig),
            license_budget=float(lic),
            fixed_costs=float(fixed),
            months=36,
            annual_discount_rate=disc / 100.0,
        )
        behavior = BehaviorParams(
            reference_coherence=m_ref,
            acquisition_sensitivity=a_sens,
            churn_sensitivity=b_sens,
            adjustment_speed=lam,
        )

        catalogs = {"Strategia A": catalog_a}
        if compare_on and catalog_b:
            catalogs["Strategia B"] = catalog_b
        results = compare(normalize(audience), catalogs, econ, behavior)
        colors = {n: charts._color(i) for i, n in enumerate(results)}

        # ---------------- KPI cards ----------------
        first_name = next(iter(results))
        base_k = results[first_name].kpis
        for name, r in results.items():
            k = r.kpis
            is_ref = name == first_name
            st.markdown(
                f'<div class="scen-title"><span class="dot" style="background:{colors[name]}"></span>'
                f'{html.escape(name)} · coerenza {pct(r.coherence, 0)} '
                f'<span class="badge {tone_of(r.label)}">{r.label}</span></div>',
                unsafe_allow_html=True,
            )

            def sub(key, fn):
                if is_ref:
                    return ""
                return f"vs A: {signed(fn, k[key] - base_k[key])}"

            kpi_row(
                [
                    kpi_card("Utenti finali", it_num(k["final_users"]), sub("final_users", lambda v: it_num(v))),
                    kpi_card("Ricavi mensili", eur_compact(k["monthly_revenue"]), sub("monthly_revenue", eur_compact)),
                    kpi_card("Costi mensili", eur_compact(k["monthly_costs"]), sub("monthly_costs", eur_compact)),
                    kpi_card(
                        "EBITDA mensile",
                        eur_compact(k["monthly_ebitda"]),
                        sub("monthly_ebitda", eur_compact) or ("Margine " + pct(k["operating_margin"])),
                        "neg" if k["monthly_ebitda"] < 0 else "pos",
                    ),
                    kpi_card("CLV (lordo)", eur(k["clv_gross"]), f"Netto CAC: {eur(k['clv_net'])}"),
                    kpi_card("CAC", eur(k["cac"]), ("LTV/CAC: n/d" if math.isnan(k["ltv_cac"]) else f"LTV/CAC: {it_num(k['ltv_cac'], 1)}x")),
                ]
            )
            st.write("")
            be = k["break_even_month"]
            cbe = k["cumulative_break_even_month"]
            kpi_row(
                [
                    kpi_card("ARPU", eur(k["arpu"], 2), "Ricavi / utenti medi"),
                    kpi_card("Churn mensile", pct(k["final_churn"], 2), f"Vita attesa ~{it_num(k['expected_lifetime_months'], 0)} mesi"),
                    kpi_card("Retention mensile", pct(k["monthly_retention"], 2), f"A 12 mesi: {pct(k['retention_12m'], 0)}"),
                    kpi_card("Margine operativo", pct(k["operating_margin"]), "EBITDA / ricavi (mese 36)"),
                    kpi_card(
                        "Break-even",
                        f"Mese {be}" if be else "Non raggiunto",
                        f"Cumulato: mese {cbe}" if cbe else "Cumulato: non raggiunto",
                        "pos" if be else "neg",
                    ),
                    kpi_card("EBITDA cumulato", eur_compact(k["total_ebitda"]), "Somma sui 36 mesi"),
                ]
            )

        # ---------------- Grafici ----------------
        st.markdown('<div class="scen-title" style="margin-top:28px">Evoluzione nel tempo</div>', unsafe_allow_html=True)
        g1, g2 = st.columns(2, gap="large")
        with g1:
            st.markdown("**Utenti**")
            show(charts.users_chart(results), "ch_users")
        with g2:
            st.markdown("**Ricavi e costi**")
            show(charts.revenue_cost_chart(results), "ch_revcost")
        g3, g4 = st.columns(2, gap="large")
        with g3:
            st.markdown("**EBITDA**")
            show(charts.ebitda_chart(results), "ch_ebitda")
        with g4:
            st.markdown("**Churn**")
            show(charts.churn_chart(results), "ch_churn")

        st.markdown("**Domanda del pubblico vs composizione del catalogo**")
        show(
            charts.genre_comparison(
                normalize(audience), {n: r.catalog for n, r in results.items()}
            ),
            "genre_cmp_tab3",
        )

        st.markdown("**Composizione dei costi mensili**")
        pick = st.selectbox("Strategia", list(results), key="cost_pick")
        show(charts.cost_breakdown_chart(results[pick]), "ch_costs")

        # ---------------- Tabella di confronto ----------------
        st.markdown('<div class="scen-title">Riepilogo a confronto</div>', unsafe_allow_html=True)
        rows = {
            "Indice di coerenza": lambda r: pct(r.coherence, 0),
            "Utenti finali": lambda r: it_num(r.kpis["final_users"]),
            "Ricavi mensili (mese 36)": lambda r: eur(r.kpis["monthly_revenue"]),
            "Costi mensili (mese 36)": lambda r: eur(r.kpis["monthly_costs"]),
            "EBITDA mensile (mese 36)": lambda r: eur(r.kpis["monthly_ebitda"]),
            "Margine operativo": lambda r: pct(r.kpis["operating_margin"]),
            "Churn mensile finale": lambda r: pct(r.kpis["final_churn"], 2),
            "Retention a 12 mesi": lambda r: pct(r.kpis["retention_12m"], 1),
            "CLV lordo": lambda r: eur(r.kpis["clv_gross"]),
            "CLV netto del CAC": lambda r: eur(r.kpis["clv_net"]),
            "Break-even mensile": lambda r: f"Mese {r.kpis['break_even_month']}" if r.kpis["break_even_month"] else "Non raggiunto",
            "Ricavi totali 36 mesi": lambda r: eur(r.kpis["total_revenue"]),
            "Costi totali 36 mesi": lambda r: eur(r.kpis["total_costs"]),
            "EBITDA totale 36 mesi": lambda r: eur(r.kpis["total_ebitda"]),
        }
        table = pd.DataFrame({n: {label: fn(r) for label, fn in rows.items()} for n, r in results.items()})
        st.table(table)

        export = pd.concat([r.df.assign(strategia=n) for n, r in results.items()], ignore_index=True)
        st.download_button(
            "Scarica i dati mensili (CSV)",
            data=export.to_csv(index=False).encode("utf-8"),
            file_name="vod_studio_simulazione.csv",
            mime="text/csv",
        )

# --------------------------------------------------------------------------- #
# Sidebar
# --------------------------------------------------------------------------- #
with st.sidebar:
    st.markdown("### VOD Studio")
    st.caption("Streaming business simulator")
    st.markdown("**Stato del modello**")
    if audience is None:
        st.caption("Definisci il pubblico nella sezione 01.")
    else:
        if coh_a is not None:
            lab = coherence_label(coh_a)
            st.markdown(
                f'Strategia A: **{coh_a * 100:.0f}%** <span class="badge {tone_of(lab)}">{lab}</span>',
                unsafe_allow_html=True,
            )
        if coh_b is not None:
            lab = coherence_label(coh_b)
            st.markdown(
                f'Strategia B: **{coh_b * 100:.0f}%** <span class="badge {tone_of(lab)}">{lab}</span>',
                unsafe_allow_html=True,
            )
    if results:
        st.markdown("**EBITDA mensile (mese 36)**")
        for n, r in results.items():
            st.caption(f"{n}: {eur_compact(r.kpis['monthly_ebitda'])}")
    st.divider()
    st.button("Ripristina valori iniziali", on_click=reset_all)
    st.markdown(
        '<div class="disclaimer">Simulatore didattico di scenario. I risultati dipendono dalle ipotesi '
        "dichiarate e non costituiscono una previsione reale.</div>",
        unsafe_allow_html=True,
    )
