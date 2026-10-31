"""Unit tests for Parts Catalog, Currency Converter, Decision Matrix & Cost Estimator."""
import pytest

from ai.vision.damage_detector import BoundingBox, DamageFinding, DamageType, SeverityLevel
from diagnostics.cost.catalog import PartCategory, PartQuality, PartsCatalog
from diagnostics.cost.currency import Currency, CurrencyConverter
from diagnostics.cost.decision_matrix import (
    DecisionMatrixEvaluator,
    DeviceValuation,
    RepairDecision,
)
from diagnostics.cost.estimator import LaborTier, RepairCostEstimator


def test_parts_catalog():
    catalog = PartsCatalog()
    parts = catalog.all_parts()
    assert len(parts) >= 10
    screens = catalog.find_compatible_parts("smartphone", category=PartCategory.DISPLAY)
    assert len(screens) >= 1
    assert any(s.quality is PartQuality.OEM for s in screens)


def test_currency_converter():
    converted_eur = CurrencyConverter.convert_from_usd(100.0, Currency.EUR)
    assert converted_eur == 92.0
    converted_inr = CurrencyConverter.convert_from_usd(10.0, Currency.INR)
    assert converted_inr == 835.0

    fmt_usd = CurrencyConverter.format_amount(149.99, Currency.USD)
    assert fmt_usd == "$149.99"
    fmt_jpy = CurrencyConverter.format_amount(100.0, Currency.JPY)
    assert "¥" in fmt_jpy

    with pytest.raises(ValueError):
        CurrencyConverter.convert_from_usd(-10.0, Currency.USD)


def test_decision_matrix():
    evaluator = DecisionMatrixEvaluator()
    # High residual value ($800 device, $120 repair) -> RECOMMEND_REPAIR
    val_high = DeviceValuation(original_msrp_usd=1000.0, age_months=6)
    res_high = evaluator.evaluate(val_high, total_repair_cost_usd=120.0)
    assert res_high.decision is RepairDecision.RECOMMEND_REPAIR
    assert res_high.repairability_score >= 7.0

    # Low residual value ($120 device, $200 repair) -> ECONOMIC_WRITE_OFF
    val_low = DeviceValuation(original_msrp_usd=400.0, age_months=48, salvage_value_usd=50.0)
    res_low = evaluator.evaluate(val_low, total_repair_cost_usd=200.0)
    assert res_low.decision is RepairDecision.ECONOMIC_WRITE_OFF_RECOMMEND_REPLACE

    # Safety hazard
    res_haz = evaluator.evaluate(val_high, total_repair_cost_usd=80.0, is_safety_hazard=True)
    assert res_haz.decision is RepairDecision.AUTHORIZED_SERVICE_ONLY


def test_cost_estimator():
    estimator = RepairCostEstimator()
    finding = DamageFinding(
        finding_id="dmg_test_01",
        damage_type=DamageType.SCREEN_CRACK_SPIDERWEB,
        severity=SeverityLevel.SEVERE,
        confidence=0.95,
        bbox=BoundingBox(0.1, 0.1, 0.9, 0.9),
        affected_component="display_assembly",
        description="Shattered screen panel",
        suggested_repair_action="Display replacement",
    )
    est = estimator.estimate(
        device_id="smartphone",
        findings=[finding],
        target_currency=Currency.USD,
    )
    assert est.parts_subtotal_usd > 0
    assert est.labor.total_labor_usd > 0
    assert est.total_cost_usd > est.parts_subtotal_usd
    assert est.formatted_total.startswith("$")
    assert "USD" in est.formatted_totals
    assert "EUR" in est.formatted_totals
