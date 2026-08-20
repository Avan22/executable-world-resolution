from pathlib import Path

from ewr.config import load_yaml
from ewr.contracts.market_data import FutureQuote, OptionRawQuote
from ewr.services.capital_constraints import StaticConstraintEngine
from ewr.services.menu_compiler import DeterministicMenuCompiler
from ewr.services.normalization import NormalizationPolicy, QuoteNormalizer


def _policy() -> NormalizationPolicy:
    raw = load_yaml(Path("configs/constraints.yaml"))
    return NormalizationPolicy(
        min_open_interest_for_shorts=raw["eligibility"]["min_open_interest_for_shorts"],
        min_daily_volume_for_shorts=raw["eligibility"]["min_daily_volume_for_shorts"],
        max_mid_width_pct_atm=raw["eligibility"]["max_mid_width_pct_atm"],
        max_mid_width_pct_wings=raw["eligibility"]["max_mid_width_pct_wings"],
        max_snapshot_deviation_seconds=raw["staleness"]["max_snapshot_deviation_seconds"],
    )


def test_quote_normalization_sets_short_eligibility_deterministically() -> None:
    normalizer = QuoteNormalizer(_policy())
    raw = OptionRawQuote(
        snapshot_ts="2026-04-22T16:00:00Z",
        source="test",
        underlying="SPX",
        option_type="P",
        expiry="2026-05-15",
        strike=5000.0,
        bid=10.0,
        ask=11.0,
        last=10.5,
        volume=200,
        open_interest=5000,
        quote_ts="2026-04-22T15:59:00Z",
        exchange="CBOE",
    )
    normalized = normalizer.normalize_option(raw, forward=5100.0)
    assert normalized.long_eligible is True
    assert normalized.short_eligible is True
    assert normalized.expiry_bucket in {"17-24", "25-35", "36-45", "46-60"}


def test_menu_compiler_drops_fully_ineligible_option() -> None:
    normalizer = QuoteNormalizer(_policy())
    raw = OptionRawQuote(
        snapshot_ts="2026-04-22T16:00:00Z",
        source="test",
        underlying="SPX",
        option_type="C",
        expiry="2026-05-15",
        strike=6000.0,
        bid=0.0,
        ask=10.0,
        last=5.0,
        volume=0,
        open_interest=0,
        quote_ts="2026-04-22T15:50:00Z",
        exchange="CBOE",
    )
    normalized = normalizer.normalize_option(raw, forward=5100.0)
    compiler = DeterministicMenuCompiler(market="SPX", chart_version="ewr-spx-v1")
    manifest = compiler.compile_menu(
        option_quotes=(normalized,),
        future_quotes=(
            FutureQuote(
                instrument_id="ES:2026-06",
                snapshot_ts="2026-04-22T16:00:00Z",
                symbol="ES",
                expiry="2026-06",
                bid=5000.0,
                ask=5000.25,
                mid=5000.125,
            ),
        ),
    )
    assert any(i.instrument_id == "ES:2026-06" for i in manifest.instruments)
    assert normalized.instrument_id in manifest.dropped_instruments


def test_constraint_engine_compiles_expected_budget_ladder() -> None:
    config = load_yaml(Path("configs/constraints.yaml"))
    compiler = DeterministicMenuCompiler(market="SPX", chart_version="ewr-spx-v1")
    manifest = compiler.compile_menu(option_quotes=(), future_quotes=())
    constraints = StaticConstraintEngine(config).build_constraints(manifest)
    assert constraints.budget_ladder == (250000, 500000, 1000000, 2500000, 5000000, 10000000)
    assert constraints.contamination_rho == 0.35
