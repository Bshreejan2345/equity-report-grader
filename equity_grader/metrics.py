"""Canonical metric dictionary: XBRL tags, report aliases, units, materiality weights, tolerances."""
from __future__ import annotations

# unit: USD_m | USD (per share) | shares_m | ratio
# kind: flow (duration) | instant (balance sheet) | derived
METRICS: dict[str, dict] = {
    "revenue": {"tags": ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet"],
                "unit": "USD_m", "kind": "flow", "materiality": 3,
                "aliases": ["revenue", "revenues", "net sales", "total net sales", "sales", "top line", "top-line"]},
    "cogs": {"tags": ["CostOfGoodsAndServicesSold", "CostOfRevenue"], "unit": "USD_m", "kind": "flow", "materiality": 1,
             "aliases": ["cost of sales", "cost of revenue", "cogs"]},
    "gross_profit": {"tags": ["GrossProfit"], "unit": "USD_m", "kind": "flow", "materiality": 2,
                     "aliases": ["gross profit", "gross margin $"]},
    "rnd": {"tags": ["ResearchAndDevelopmentExpense"], "unit": "USD_m", "kind": "flow", "materiality": 1,
            "aliases": ["r&d", "research and development"]},
    "sga": {"tags": ["SellingGeneralAndAdministrativeExpense"], "unit": "USD_m", "kind": "flow", "materiality": 1,
            "aliases": ["sg&a", "selling, general and administrative"]},
    "operating_income": {"tags": ["OperatingIncomeLoss"], "unit": "USD_m", "kind": "flow", "materiality": 2,
                         "aliases": ["operating income", "ebit", "operating profit"]},
    "pretax_income": {"tags": ["IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest"],
                      "unit": "USD_m", "kind": "flow", "materiality": 1, "aliases": ["pretax income", "pre-tax income", "income before taxes"]},
    "income_tax": {"tags": ["IncomeTaxExpenseBenefit"], "unit": "USD_m", "kind": "flow", "materiality": 1,
                   "aliases": ["income tax", "tax expense", "provision for income taxes"]},
    "net_income": {"tags": ["NetIncomeLoss"], "unit": "USD_m", "kind": "flow", "materiality": 3,
                   "aliases": ["net income", "net profit", "earnings", "net earnings"]},
    "eps_diluted": {"tags": ["EarningsPerShareDiluted"], "unit": "USD", "kind": "flow", "materiality": 3,
                    "aliases": ["diluted eps", "eps", "earnings per share", "eps (diluted)"]},
    "shares_diluted": {"tags": ["WeightedAverageNumberOfDilutedSharesOutstanding"], "unit": "shares_m", "kind": "flow",
                       "materiality": 1, "aliases": ["diluted shares", "diluted share count", "weighted diluted shares"]},
    "da": {"tags": ["DepreciationDepletionAndAmortization", "DepreciationAmortizationAndAccretionNet"], "unit": "USD_m",
           "kind": "flow", "materiality": 1, "aliases": ["d&a", "depreciation and amortization"]},
    "sbc": {"tags": ["ShareBasedCompensation", "AllocatedShareBasedCompensationExpense"], "unit": "USD_m", "kind": "flow",
            "materiality": 1, "aliases": ["stock-based compensation", "share-based compensation", "sbc"]},
    "cfo": {"tags": ["NetCashProvidedByUsedInOperatingActivities"], "unit": "USD_m", "kind": "flow", "materiality": 2,
            "aliases": ["operating cash flow", "cash from operations", "cfo", "cash flow from operations"]},
    "capex": {"tags": ["PaymentsToAcquirePropertyPlantAndEquipment"], "unit": "USD_m", "kind": "flow", "materiality": 1,
              "aliases": ["capex", "capital expenditure", "capital expenditures"]},
    "dividends": {"tags": ["PaymentsOfDividends", "PaymentsOfDividendsCommonStock"], "unit": "USD_m", "kind": "flow",
                  "materiality": 1, "aliases": ["dividends paid", "dividends"]},
    "buybacks": {"tags": ["PaymentsForRepurchaseOfCommonStock"], "unit": "USD_m", "kind": "flow", "materiality": 1,
                 "aliases": ["buybacks", "share repurchases", "repurchases"]},
    "cash": {"tags": ["CashAndCashEquivalentsAtCarryingValue"], "unit": "USD_m", "kind": "instant", "materiality": 1,
             "aliases": ["cash and cash equivalents", "cash"]},
    "mkt_sec_current": {"tags": ["MarketableSecuritiesCurrent"], "unit": "USD_m", "kind": "instant", "materiality": 1, "aliases": []},
    "mkt_sec_noncurrent": {"tags": ["MarketableSecuritiesNoncurrent"], "unit": "USD_m", "kind": "instant", "materiality": 1, "aliases": []},
    "receivables": {"tags": ["AccountsReceivableNetCurrent"], "unit": "USD_m", "kind": "instant", "materiality": 1,
                    "aliases": ["accounts receivable", "receivables"]},
    "inventory": {"tags": ["InventoryNet"], "unit": "USD_m", "kind": "instant", "materiality": 1, "aliases": ["inventory", "inventories"]},
    "total_assets": {"tags": ["Assets"], "unit": "USD_m", "kind": "instant", "materiality": 2, "aliases": ["total assets"]},
    "total_liabilities": {"tags": ["Liabilities"], "unit": "USD_m", "kind": "instant", "materiality": 1, "aliases": ["total liabilities"]},
    "liab_and_equity": {"tags": ["LiabilitiesAndStockholdersEquity"], "unit": "USD_m", "kind": "instant", "materiality": 1, "aliases": []},
    "equity": {"tags": ["StockholdersEquity"], "unit": "USD_m", "kind": "instant", "materiality": 2,
               "aliases": ["shareholders' equity", "stockholders' equity", "total equity"]},
    "ltd_noncurrent": {"tags": ["LongTermDebtNoncurrent"], "unit": "USD_m", "kind": "instant", "materiality": 1, "aliases": []},
    "ltd_current": {"tags": ["LongTermDebtCurrent"], "unit": "USD_m", "kind": "instant", "materiality": 1, "aliases": []},
    "commercial_paper": {"tags": ["CommercialPaper"], "unit": "USD_m", "kind": "instant", "materiality": 1, "aliases": []},
    "operating_lease_liab": {"tags": ["OperatingLeaseLiability"], "unit": "USD_m", "kind": "instant", "materiality": 1, "aliases": []},
    "payables": {"tags": ["AccountsPayableCurrent"], "unit": "USD_m", "kind": "instant", "materiality": 1, "aliases": ["accounts payable"]},
    # ---- derived (computed identically by every source agent, definitions recorded) ----
    "ebitda": {"unit": "USD_m", "kind": "derived", "materiality": 3, "definition": "operating_income + da",
               "aliases": ["ebitda"]},
    "fcf": {"unit": "USD_m", "kind": "derived", "materiality": 3, "definition": "cfo - capex",
            "aliases": ["free cash flow", "fcf"]},
    "total_debt": {"unit": "USD_m", "kind": "derived", "materiality": 2,
                   "definition": "ltd_noncurrent + ltd_current + commercial_paper (excl. leases)",
                   "aliases": ["total debt", "gross debt"]},
    "net_cash": {"unit": "USD_m", "kind": "derived", "materiality": 3,
                 "definition": "cash + mkt_sec_current + mkt_sec_noncurrent - total_debt",
                 "aliases": ["net cash", "net debt"]},
    "gross_margin": {"unit": "ratio", "kind": "derived", "materiality": 2, "definition": "gross_profit / revenue",
                     "aliases": ["gross margin"]},
    "operating_margin": {"unit": "ratio", "kind": "derived", "materiality": 2, "definition": "operating_income / revenue",
                         "aliases": ["operating margin", "ebit margin"]},
    "net_margin": {"unit": "ratio", "kind": "derived", "materiality": 1, "definition": "net_income / revenue",
                   "aliases": ["net margin"]},
    "revenue_growth": {"unit": "ratio", "kind": "derived", "materiality": 2, "definition": "revenue_t / revenue_t-1 - 1",
                       "aliases": ["revenue growth", "sales growth"]},
    "eps_growth": {"unit": "ratio", "kind": "derived", "materiality": 2, "definition": "eps_t / eps_t-1 - 1",
                   "aliases": ["eps growth"]},
    "effective_tax_rate": {"unit": "ratio", "kind": "derived", "materiality": 1, "definition": "income_tax / pretax_income",
                           "aliases": ["effective tax rate", "tax rate"]},
}

# Tolerances for MATCH by unit
TOLERANCE = {"USD_m": 0.001, "USD": 0.01, "shares_m": 0.005, "ratio": 0.0015}  # USD is absolute $0.01; ratio abs


def within_tol(unit: str, a: float, b: float) -> bool:
    if unit == "USD":
        return abs(a - b) <= TOLERANCE["USD"] + 1e-9
    if unit == "ratio":
        return abs(a - b) <= TOLERANCE["ratio"]
    base = max(abs(a), abs(b), 1e-9)
    return abs(a - b) / base <= TOLERANCE[unit]


def derive(get) -> dict[str, float | None]:
    """Compute derived metrics from a getter get(metric)->value|None for one fiscal year."""
    def g(m):
        return get(m)

    out: dict[str, float | None] = {}
    oi, da = g("operating_income"), g("da")
    out["ebitda"] = oi + da if oi is not None and da is not None else None
    cfo, capex = g("cfo"), g("capex")
    out["fcf"] = cfo - capex if cfo is not None and capex is not None else None
    parts = [g("ltd_noncurrent"), g("ltd_current"), g("commercial_paper")]
    out["total_debt"] = sum(p for p in parts if p is not None) if any(p is not None for p in parts) else None
    cash_parts = [g("cash"), g("mkt_sec_current"), g("mkt_sec_noncurrent")]
    if out["total_debt"] is not None and g("cash") is not None:
        out["net_cash"] = sum(p for p in cash_parts if p is not None) - out["total_debt"]
    else:
        out["net_cash"] = None
    rev = g("revenue")
    for name, num in (("gross_margin", "gross_profit"), ("operating_margin", "operating_income"), ("net_margin", "net_income")):
        n = g(num)
        out[name] = n / rev if n is not None and rev else None
    pt, tax = g("pretax_income"), g("income_tax")
    out["effective_tax_rate"] = tax / pt if pt and tax is not None else None
    return out
