"""
Motore economico di VOD Studio – Streaming Business Simulator.

Questo modulo NON dipende da Streamlit né da Plotly: contiene solo la logica
di calcolo, in modo da poter essere testato in modo indipendente (vedi tests/).

Tutti i coefficienti sono raccolti in due dataclass (EconomicParams e
BehaviorParams) con valori iniziali dichiarati e modificabili.


Si tratta di un simulatore di scenario a scopo dimostrativo e didattico:
non è una previsione dell'andamento reale di alcuna piattaforma.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Mapping

import pandas as pd

# --------------------------------------------------------------------------- #
# Costanti
# --------------------------------------------------------------------------- #
GENRES: list[str] = [
    "Azione",
    "Commedia",
    "Thriller",
    "Fantascienza",
    "Documentari",
    "Animazione",
]

# Soglie qualitative dell'indice di coerenza (convenzionali, modificabili)
THRESHOLD_HIGH = 0.75
THRESHOLD_PARTIAL = 0.45

# Limiti tecnici del churn mensile (evitano divisioni per zero / valori assurdi)
CHURN_FLOOR = 0.001
CHURN_CEIL = 0.99


# --------------------------------------------------------------------------- #
# Parametri
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class EconomicParams:
    """Parametri economici (identici per tutte le strategie confrontate)."""

    price: float = 9.99                    # € / mese per abbonato
    initial_users: float = 50_000          # abbonati al mese 0
    base_new_users: float = 6_000          # nuovi abbonati/mese a coerenza neutra
    base_churn: float = 0.04               # churn mensile a coerenza neutra
    cac: float = 25.0                      # € per nuovo abbonato acquisito
    delivery_cost_per_user: float = 1.20   # € / mese per abbonato (CDN, infra)
    original_budget: float = 400_000       # € / mese produzioni originali
    license_budget: float = 150_000        # € / mese contenuti in licenza
    fixed_costs: float = 120_000           # € / mese costi fissi
    months: int = 36                       # orizzonte temporale
    annual_discount_rate: float = 0.10     # tasso di sconto annuo (solo per il CLV)

    def __post_init__(self) -> None:
        non_negative = {
            "price": self.price,
            "initial_users": self.initial_users,
            "base_new_users": self.base_new_users,
            "cac": self.cac,
            "delivery_cost_per_user": self.delivery_cost_per_user,
            "original_budget": self.original_budget,
            "license_budget": self.license_budget,
            "fixed_costs": self.fixed_costs,
            "annual_discount_rate": self.annual_discount_rate,
        }
        for name, value in non_negative.items():
            if value < 0:
                raise ValueError(f"Il parametro '{name}' non può essere negativo.")
        if not (0 < self.base_churn < 1):
            raise ValueError("Il churn di base deve essere compreso tra 0 e 1 (esclusi).")
        if int(self.months) < 1:
            raise ValueError("L'orizzonte temporale deve essere di almeno 1 mese.")


@dataclass(frozen=True)
class BehaviorParams:
    """
    Coefficienti comportamentali: traducono la coerenza M in effetti economici.

    Tutti gli effetti sono proporzionali allo scarto (M_eff - M_rif):
    con M = M_rif il modello coincide con lo scenario base, senza bonus né malus.
    """

    reference_coherence: float = 0.50      # M_rif: livello neutro di coerenza
    acquisition_sensitivity: float = 1.00  # a: effetto su interesse / nuovi utenti
    churn_sensitivity: float = 0.60        # b: effetto sul churn
    adjustment_speed: float = 0.15         # λ: velocità di adeguamento mensile (0-1]

    def __post_init__(self) -> None:
        if not (0 <= self.reference_coherence <= 1):
            raise ValueError("La coerenza di riferimento deve essere tra 0 e 1.")
        if self.acquisition_sensitivity < 0 or self.churn_sensitivity < 0:
            raise ValueError("Le sensibilità non possono essere negative.")
        if not (0 < self.adjustment_speed <= 1):
            raise ValueError("La velocità di adeguamento deve essere in (0, 1].")


# --------------------------------------------------------------------------- #
# Distribuzioni e coerenza
# --------------------------------------------------------------------------- #
def normalize(weights: Mapping[str, float]) -> dict[str, float]:
    """
    Normalizza dei pesi non negativi in quote che sommano a 1.

    Restituisce un dizionario con TUTTI i generi (quelli assenti valgono 0).
    Solleva ValueError se un genere è sconosciuto o se la somma è zero.
    """
    unknown = set(weights) - set(GENRES)
    if unknown:
        raise ValueError(f"Generi sconosciuti: {sorted(unknown)}")
    clean = {g: max(float(weights.get(g, 0.0)), 0.0) for g in GENRES}
    total = sum(clean.values())
    if total <= 0:
        raise ValueError("Seleziona almeno un genere con peso maggiore di zero.")
    return {g: v / total for g, v in clean.items()}


def coherence_index(demand: Mapping[str, float], catalog: Mapping[str, float]) -> float:
    """
    Indice di coerenza  M = 1 - 1/2 * Σ_g |P_g - C_g|   (valore in [0, 1]).

    È una semplificazione: misura l'allineamento strategico tra distribuzione
    della domanda (P) e degli investimenti produttivi (C), non la qualità del
    catalogo. Equivale a 1 - distanza di variazione totale tra le due
    distribuzioni.
    """
    p = normalize(demand)
    c = normalize(catalog)
    m = 1.0 - 0.5 * sum(abs(p[g] - c[g]) for g in GENRES)
    return min(1.0, max(0.0, m))


def coherence_label(m: float) -> str:
    """Indicazione qualitativa associata a M."""
    if m >= THRESHOLD_HIGH:
        return "Alta coerenza"
    if m >= THRESHOLD_PARTIAL:
        return "Coerenza parziale"
    return "Bassa coerenza"


# --------------------------------------------------------------------------- #
# Simulazione
# --------------------------------------------------------------------------- #
@dataclass
class ScenarioResult:
    name: str
    demand: dict[str, float]
    catalog: dict[str, float]
    coherence: float
    label: str
    df: pd.DataFrame
    kpis: dict = field(default_factory=dict)


def monthly_discount_rate(annual_rate: float) -> float:
    """Tasso mensile equivalente a un tasso annuo composto."""
    return (1.0 + annual_rate) ** (1.0 / 12.0) - 1.0


def simulate(
    name: str,
    demand: Mapping[str, float],
    catalog: Mapping[str, float],
    econ: EconomicParams | None = None,
    behavior: BehaviorParams | None = None,
) -> ScenarioResult:
    """
    Simula l'evoluzione mensile della piattaforma per `econ.months` mesi.

    Passi di calcolo per ogni mese t:
      1. M_eff,t = M_eff,t-1 + λ (M - M_eff,t-1)         con M_eff,0 = M_rif
      2. scarto  = M_eff,t - M_rif
      3. interesse_t = max(0, 1 + a · scarto)
      4. Nuovi_t   = NuoviBase · interesse_t
      5. churn_t   = BaseChurn · (1 - b · scarto)         (limitato a [0,1%; 99%])
      6. Utenti_t  = Utenti_t-1 · (1 - churn_t) + Nuovi_t
      7. UtentiMedi_t = (Utenti_t-1 + Utenti_t) / 2
      8. Ricavi_t  = UtentiMedi_t · Prezzo
      9. Costi: produzioni + licenze + erogazione + CAC + fissi (voci distinte)
     10. EBITDA_t = Ricavi_t - Costi_t
    """
    econ = econ or EconomicParams()
    behavior = behavior or BehaviorParams()

    p = normalize(demand)
    c = normalize(catalog)
    m = coherence_index(p, c)

    months = int(econ.months)
    d_month = monthly_discount_rate(econ.annual_discount_rate)
    unit_margin = econ.price - econ.delivery_cost_per_user

    m_eff = behavior.reference_coherence
    users_prev = float(econ.initial_users)
    cumulative = 0.0
    rows = []

    for t in range(1, months + 1):
        # 1-2) coerenza percepita (si adegua gradualmente) e scarto dal neutro
        m_eff = m_eff + behavior.adjustment_speed * (m - m_eff)
        shift = m_eff - behavior.reference_coherence

        # 3-5) effetti su interesse, acquisizione e churn
        interest = max(0.0, 1.0 + behavior.acquisition_sensitivity * shift)
        new_users = econ.base_new_users * interest
        churn = econ.base_churn * (1.0 - behavior.churn_sensitivity * shift)
        churn = min(CHURN_CEIL, max(CHURN_FLOOR, churn))

        # 6-7) utenti
        users_end = users_prev * (1.0 - churn) + new_users
        users_avg = (users_prev + users_end) / 2.0

        # 8) ricavi
        revenue = users_avg * econ.price

        # 9) costi (ogni voce compare una sola volta)
        cost_original = econ.original_budget
        cost_licenses = econ.license_budget
        cost_delivery = users_avg * econ.delivery_cost_per_user
        cost_cac = new_users * econ.cac
        cost_fixed = econ.fixed_costs
        cost_total = cost_original + cost_licenses + cost_delivery + cost_cac + cost_fixed

        # 10) risultato
        ebitda = revenue - cost_total
        cumulative += ebitda

        # CLV: margine unitario scontato su vita attesa (serie geometrica)
        clv_gross = unit_margin * (1.0 + d_month) / (churn + d_month)
        clv_net = clv_gross - econ.cac
        ltv_cac = clv_gross / econ.cac if econ.cac > 0 else math.nan

        rows.append(
            {
                "month": t,
                "coherence_eff": m_eff,
                "interest_index": interest,
                "new_users": new_users,
                "churn": churn,
                "retention": 1.0 - churn,
                "users_start": users_prev,
                "users_end": users_end,
                "users_avg": users_avg,
                "revenue": revenue,
                "cost_original": cost_original,
                "cost_licenses": cost_licenses,
                "cost_delivery": cost_delivery,
                "cost_cac": cost_cac,
                "cost_fixed": cost_fixed,
                "cost_total": cost_total,
                "ebitda": ebitda,
                "margin": ebitda / revenue if revenue > 0 else math.nan,
                "ebitda_cumulative": cumulative,
                "arpu": revenue / users_avg if users_avg > 0 else 0.0,
                "lifetime_months": 1.0 / churn,
                "clv_gross": clv_gross,
                "clv_net": clv_net,
                "ltv_cac": ltv_cac,
            }
        )
        users_prev = users_end

    df = pd.DataFrame(rows)
    result = ScenarioResult(
        name=name,
        demand=p,
        catalog=c,
        coherence=m,
        label=coherence_label(m),
        df=df,
    )
    result.kpis = summarize(df, econ)
    return result


def _first_month(mask: pd.Series, months: pd.Series) -> int | None:
    hits = months[mask]
    return int(hits.iloc[0]) if len(hits) else None


def summarize(df: pd.DataFrame, econ: EconomicParams) -> dict:
    """KPI riassuntivi (valori dell'ultimo mese e totali sull'orizzonte)."""
    last = df.iloc[-1]
    contribution = econ.price - econ.delivery_cost_per_user
    committed = econ.original_budget + econ.license_budget + econ.fixed_costs
    return {
        "final_users": float(last["users_end"]),
        "monthly_revenue": float(last["revenue"]),
        "monthly_costs": float(last["cost_total"]),
        "monthly_ebitda": float(last["ebitda"]),
        "operating_margin": float(last["margin"]),
        "arpu": float(last["arpu"]),
        "cac": float(econ.cac),
        "final_churn": float(last["churn"]),
        "monthly_retention": float(last["retention"]),
        "retention_12m": float(last["retention"]) ** 12,
        "expected_lifetime_months": float(last["lifetime_months"]),
        "clv_gross": float(last["clv_gross"]),
        "clv_net": float(last["clv_net"]),
        "ltv_cac": float(last["ltv_cac"]),
        "break_even_month": _first_month(df["ebitda"] >= 0, df["month"]),
        "cumulative_break_even_month": _first_month(
            df["ebitda_cumulative"] >= 0, df["month"]
        ),
        # Utenti necessari a coprire i costi non variabili (esclude il CAC)
        "break_even_users_ex_cac": committed / contribution if contribution > 0 else None,
        "total_revenue": float(df["revenue"].sum()),
        "total_costs": float(df["cost_total"].sum()),
        "total_ebitda": float(df["ebitda"].sum()),
    }


def compare(
    demand: Mapping[str, float],
    catalogs: Mapping[str, Mapping[str, float]],
    econ: EconomicParams | None = None,
    behavior: BehaviorParams | None = None,
) -> dict[str, ScenarioResult]:
    """
    Simula più strategie di catalogo a PARITÀ di domanda, parametri economici
    e coefficienti comportamentali: l'unica differenza è la composizione degli
    investimenti produttivi.
    """
    econ = econ or EconomicParams()
    behavior = behavior or BehaviorParams()
    return {
        name: simulate(name, demand, catalog, econ, behavior)
        for name, catalog in catalogs.items()
    }
