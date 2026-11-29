import math
import os
import random
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from model import (  # noqa: E402
    GENRES,
    BehaviorParams,
    EconomicParams,
    coherence_index,
    coherence_label,
    compare,
    monthly_discount_rate,
    normalize,
    simulate,
)

DEMAND = {"Azione": 70, "Thriller": 20, "Commedia": 10}
SCENARIO_A = {"Azione": 70, "Thriller": 20, "Commedia": 10}
SCENARIO_B = {"Commedia": 70, "Animazione": 20, "Documentari": 10}


# ------------------------------ normalizzazione ---------------------------- #
def test_normalize_sums_to_one_and_covers_all_genres():
    n = normalize({"Azione": 3, "Thriller": 1})
    assert set(n) == set(GENRES)
    assert sum(n.values()) == pytest.approx(1.0)
    assert n["Azione"] == pytest.approx(0.75)
    assert n["Commedia"] == 0.0


def test_normalize_rejects_empty_and_unknown():
    with pytest.raises(ValueError):
        normalize({})
    with pytest.raises(ValueError):
        normalize({"Azione": 0})
    with pytest.raises(ValueError):
        normalize({"Western": 10})


# ------------------------------ coerenza ----------------------------------- #
def test_coherence_identical_distributions_is_one():
    assert coherence_index(DEMAND, SCENARIO_A) == pytest.approx(1.0)


def test_coherence_disjoint_distributions_is_zero():
    assert coherence_index({"Azione": 1}, {"Commedia": 1}) == pytest.approx(0.0)


def test_coherence_specification_scenario_b():
    # Unico genere in comune: Commedia (10% vs 70%) -> sovrapposizione 10%
    assert coherence_index(DEMAND, SCENARIO_B) == pytest.approx(0.10)


def test_coherence_symmetric_and_bounded():
    rng = random.Random(42)
    for _ in range(200):
        p = {g: rng.random() for g in GENRES}
        c = {g: rng.random() for g in GENRES}
        m = coherence_index(p, c)
        assert 0.0 <= m <= 1.0
        assert m == pytest.approx(coherence_index(c, p))


def test_coherence_is_scale_invariant():
    assert coherence_index({"Azione": 50, "Thriller": 50}, {"Azione": 1}) == pytest.approx(0.5)
    assert coherence_index({"Azione": 5, "Thriller": 5}, {"Azione": 100}) == pytest.approx(0.5)


def test_coherence_labels():
    assert coherence_label(0.95) == "Alta coerenza"
    assert coherence_label(0.60) == "Coerenza parziale"
    assert coherence_label(0.10) == "Bassa coerenza"


# ------------------------------ simulazione -------------------------------- #
@pytest.fixture
def econ():
    return EconomicParams()


def test_horizon_is_36_months(econ):
    r = simulate("A", DEMAND, SCENARIO_A, econ)
    assert len(r.df) == 36
    assert list(r.df["month"]) == list(range(1, 37))


def test_user_recursion_holds(econ):
    r = simulate("A", DEMAND, SCENARIO_A, econ)
    df = r.df
    assert df.loc[0, "users_start"] == econ.initial_users
    for i in range(len(df)):
        expected = df.loc[i, "users_start"] * (1 - df.loc[i, "churn"]) + df.loc[i, "new_users"]
        assert df.loc[i, "users_end"] == pytest.approx(expected)
        if i > 0:
            assert df.loc[i, "users_start"] == pytest.approx(df.loc[i - 1, "users_end"])


def test_revenue_is_average_users_times_price(econ):
    df = simulate("A", DEMAND, SCENARIO_A, econ).df
    avg = (df["users_start"] + df["users_end"]) / 2
    assert (df["revenue"] - avg * econ.price).abs().max() < 1e-6
    assert (df["arpu"] - econ.price).abs().max() < 1e-9


def test_costs_are_separate_and_not_double_counted(econ):
    df = simulate("A", DEMAND, SCENARIO_A, econ).df
    parts = (
        df["cost_original"]
        + df["cost_licenses"]
        + df["cost_delivery"]
        + df["cost_cac"]
        + df["cost_fixed"]
    )
    assert (df["cost_total"] - parts).abs().max() < 1e-6
    assert (df["ebitda"] - (df["revenue"] - df["cost_total"])).abs().max() < 1e-6
    # ogni voce dipende solo dal proprio driver
    assert (df["cost_original"] == econ.original_budget).all()
    assert (df["cost_licenses"] == econ.license_budget).all()
    assert (df["cost_fixed"] == econ.fixed_costs).all()
    assert (df["cost_cac"] - df["new_users"] * econ.cac).abs().max() < 1e-6
    assert (df["cost_delivery"] - df["users_avg"] * econ.delivery_cost_per_user).abs().max() < 1e-6


def test_neutral_coherence_reproduces_base_scenario(econ):
    # M = 0.5 = M_rif -> nessun bonus né malus
    r = simulate("N", {"Azione": 1}, {"Azione": 0.5, "Commedia": 0.5}, econ)
    assert r.coherence == pytest.approx(0.5)
    assert (r.df["new_users"] - econ.base_new_users).abs().max() < 1e-9
    assert (r.df["churn"] - econ.base_churn).abs().max() < 1e-12


def test_higher_coherence_improves_every_driver(econ):
    good = simulate("A", DEMAND, SCENARIO_A, econ)
    bad = simulate("B", DEMAND, SCENARIO_B, econ)
    assert good.coherence > bad.coherence
    assert good.kpis["final_users"] > bad.kpis["final_users"]
    assert good.kpis["final_churn"] < bad.kpis["final_churn"]
    assert good.kpis["monthly_revenue"] > bad.kpis["monthly_revenue"]
    assert good.kpis["monthly_ebitda"] > bad.kpis["monthly_ebitda"]
    assert good.kpis["clv_gross"] > bad.kpis["clv_gross"]
    assert good.kpis["retention_12m"] > bad.kpis["retention_12m"]
    assert good.df.loc[35, "interest_index"] > bad.df.loc[35, "interest_index"]


def test_effects_are_gradual_not_a_crash(econ):
    bad = simulate("B", DEMAND, SCENARIO_B, econ).df
    # il primo mese il churn è ancora vicino a quello di base
    assert abs(bad.loc[0, "churn"] - econ.base_churn) < 0.2 * econ.base_churn
    # il churn peggiora in modo monotono, senza salti
    assert bad["churn"].is_monotonic_increasing
    # nel caso peggiore i ricavi non crollano
    assert bad["revenue"].iloc[-1] > 0.5 * bad["revenue"].iloc[0]


def test_coherence_ramps_towards_target(econ):
    r = simulate("A", DEMAND, SCENARIO_A, econ)
    eff = r.df["coherence_eff"]
    assert eff.is_monotonic_increasing
    assert eff.iloc[-1] <= r.coherence + 1e-12


def test_instant_adjustment_applies_full_effect_from_month_one(econ):
    beh = BehaviorParams(adjustment_speed=1.0)
    r = simulate("A", DEMAND, SCENARIO_A, econ, beh)
    assert r.df.loc[0, "coherence_eff"] == pytest.approx(r.coherence)


def test_zero_sensitivity_removes_catalog_effect(econ):
    beh = BehaviorParams(acquisition_sensitivity=0.0, churn_sensitivity=0.0)
    a = simulate("A", DEMAND, SCENARIO_A, econ, beh)
    b = simulate("B", DEMAND, SCENARIO_B, econ, beh)
    assert a.kpis["final_users"] == pytest.approx(b.kpis["final_users"])


def test_parameters_change_results():
    base = simulate("A", DEMAND, SCENARIO_A, EconomicParams())
    pricey = simulate("A", DEMAND, SCENARIO_A, EconomicParams(price=14.99))
    costly = simulate("A", DEMAND, SCENARIO_A, EconomicParams(fixed_costs=500_000))
    assert pricey.kpis["monthly_revenue"] > base.kpis["monthly_revenue"]
    assert costly.kpis["monthly_ebitda"] < base.kpis["monthly_ebitda"]


def test_scenarios_comparable_under_equal_conditions(econ):
    res = compare(DEMAND, {"A": SCENARIO_A, "B": SCENARIO_B}, econ)
    a, b = res["A"].df, res["B"].df
    for col in ("cost_original", "cost_licenses", "cost_fixed"):
        assert (a[col] == b[col]).all()
    assert a.loc[0, "users_start"] == b.loc[0, "users_start"]
    assert res["A"].kpis["cac"] == res["B"].kpis["cac"]


# ------------------------------ CLV ---------------------------------------- #
def test_clv_without_discount_is_margin_over_churn():
    econ = EconomicParams(annual_discount_rate=0.0)
    df = simulate("A", DEMAND, SCENARIO_A, econ).df
    row = df.iloc[-1]
    margin = econ.price - econ.delivery_cost_per_user
    assert row["clv_gross"] == pytest.approx(margin / row["churn"])
    assert row["clv_net"] == pytest.approx(row["clv_gross"] - econ.cac)
    assert row["ltv_cac"] == pytest.approx(row["clv_gross"] / econ.cac)


def test_clv_matches_explicit_discounted_sum():
    econ = EconomicParams(annual_discount_rate=0.12)
    row = simulate("A", DEMAND, SCENARIO_A, econ).df.iloc[-1]
    d = monthly_discount_rate(econ.annual_discount_rate)
    margin = econ.price - econ.delivery_cost_per_user
    brute = sum(margin * ((1 - row["churn"]) / (1 + d)) ** k for k in range(5000))
    assert row["clv_gross"] == pytest.approx(brute, rel=1e-6)


def test_clv_decreases_when_churn_increases(econ):
    good = simulate("A", DEMAND, SCENARIO_A, econ).kpis["clv_gross"]
    bad = simulate("B", DEMAND, SCENARIO_B, econ).kpis["clv_gross"]
    assert good > bad


def test_zero_cac_gives_nan_ratio():
    r = simulate("A", DEMAND, SCENARIO_A, EconomicParams(cac=0.0))
    assert math.isnan(r.kpis["ltv_cac"])


# ------------------------------ break-even --------------------------------- #
def test_break_even_detected_when_profitable():
    econ = EconomicParams(original_budget=0, license_budget=0, fixed_costs=0)
    k = simulate("A", DEMAND, SCENARIO_A, econ).kpis
    assert k["break_even_month"] == 1
    assert k["cumulative_break_even_month"] == 1


def test_break_even_none_when_never_profitable():
    econ = EconomicParams(original_budget=5_000_000)
    k = simulate("A", DEMAND, SCENARIO_A, econ).kpis
    assert k["break_even_month"] is None
    assert k["cumulative_break_even_month"] is None


def test_break_even_users_formula(econ):
    k = simulate("A", DEMAND, SCENARIO_A, econ).kpis
    expected = (econ.original_budget + econ.license_budget + econ.fixed_costs) / (
        econ.price - econ.delivery_cost_per_user
    )
    assert k["break_even_users_ex_cac"] == pytest.approx(expected)


def test_cumulative_ebitda_is_running_sum(econ):
    df = simulate("A", DEMAND, SCENARIO_A, econ).df
    assert df["ebitda_cumulative"].iloc[-1] == pytest.approx(df["ebitda"].sum())


# ------------------------------ validazione -------------------------------- #
def test_invalid_parameters_are_rejected():
    with pytest.raises(ValueError):
        EconomicParams(price=-1)
    with pytest.raises(ValueError):
        EconomicParams(base_churn=0)
    with pytest.raises(ValueError):
        EconomicParams(months=0)
    with pytest.raises(ValueError):
        BehaviorParams(adjustment_speed=0)
    with pytest.raises(ValueError):
        BehaviorParams(reference_coherence=1.5)
