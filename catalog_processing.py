import json
import math

import pandas as pd

from matcher import match_to_master_catalog

TARGET_MET_STATUS = "🟢 Target Met"
TIGHT_MARGIN_STATUS = "🟡 Tight Margin"
LOW_MARGIN_STATUS = "🔴 Alert"
MISSING_VENDOR_PRICE_STATUS = "⚪ Missing vendor price"


def apply_pricing_rules(
    products: pd.DataFrame,
    vendor_discount_pct: float,
    target_margin_pct: float,
) -> pd.DataFrame:
    """Return product rows with company-side pricing and target-relative health."""
    priced = products.copy()
    vendor_prices = pd.to_numeric(priced["vendor_price"], errors="coerce")
    vendor_prices = vendor_prices.replace([math.inf, -math.inf], float("nan"))
    vendor_prices = vendor_prices.where(vendor_prices.gt(0))

    calculated_cost = vendor_prices * (1 - vendor_discount_pct / 100)
    dynamic_selling_price = calculated_cost / (1 - target_margin_pct / 100)
    projected_profit = dynamic_selling_price - calculated_cost
    achieved_margin = (projected_profit / dynamic_selling_price) * 100

    priced["vendor_price"] = vendor_prices
    priced["calculated_cost"] = calculated_cost
    priced["dynamic_selling_price"] = dynamic_selling_price
    priced["projected_profit"] = projected_profit
    priced["achieved_margin"] = achieved_margin
    priced["margin_status"] = MISSING_VENDOR_PRICE_STATUS
    margin_shortfall = target_margin_pct - achieved_margin
    epsilon = 1e-9
    priced.loc[margin_shortfall.le(epsilon), "margin_status"] = TARGET_MET_STATUS
    priced.loc[
        margin_shortfall.gt(epsilon) & margin_shortfall.le(5 + epsilon),
        "margin_status",
    ] = TIGHT_MARGIN_STATUS
    priced.loc[margin_shortfall.gt(5 + epsilon), "margin_status"] = LOW_MARGIN_STATUS
    return priced


def apply_catalog_matches(
    products: pd.DataFrame,
    master_catalog: pd.DataFrame | None,
) -> pd.DataFrame:
    matched = products.copy()
    matches = [
        match_to_master_catalog(
            "" if pd.isna(item_name) else str(item_name),
            master_catalog,
        )
        for item_name in matched["item_name"]
    ]
    matched["image_url"] = [match["image_url"] for match in matches]
    matched["matched_master_sku"] = [
        match["matched_master_sku"] for match in matches
    ]
    if master_catalog is None or master_catalog.empty:
        matched["match_score"] = float("nan")
    else:
        matched["match_score"] = pd.to_numeric(
            [match["confidence"] for match in matches],
            errors="coerce",
        ).clip(0, 100)
    matched["status"] = [match["status"] for match in matches]
    return matched


def process_catalog(
    products: list[dict],
    master_catalog: pd.DataFrame | None,
    vendor_discount_pct: float,
    target_margin_pct: float,
) -> list[dict]:
    if not products:
        return []
    matched = apply_catalog_matches(pd.DataFrame(products), master_catalog)
    priced = apply_pricing_rules(matched, vendor_discount_pct, target_margin_pct)
    return json.loads(priced.to_json(orient="records"))
