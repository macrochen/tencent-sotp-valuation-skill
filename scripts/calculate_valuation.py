#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
核心估值计算模块 —— 巴菲特式分部估值法。

公式：
    腾讯合理价值 = 经营盈利 × (1 - 所得税率) × 合理PE + 投资组合价值
"""

from typing import Any


def calculate_valuation(
    operating_profit: float,
    effective_tax_rate: float,
    shares_outstanding: float,
    listed_invest_value: float,
    unlisted_invest_value: float,
    net_cash: float,
    current_price_hkd: float,
    hkd_cny_rate: float = 0.91,
    liquidity_discount: float = 0.8,
    pe_scenarios: dict[str, int] | None = None,
) -> dict[str, Any]:
    """计算腾讯分部估值。

    参数（单位约定）：
        operating_profit:       经营盈利（亿元 RMB）
        effective_tax_rate:     实际所得税率（小数，如 0.20）
        shares_outstanding:     总股本（亿股）
        listed_invest_value:    上市投资公允价值（亿元 RMB）
        unlisted_invest_value:  非上市投资账面价值（亿元 RMB）
        net_cash:               净现金（亿元 RMB）
        current_price_hkd:      当前股价（港元）
        hkd_cny_rate:           港币兑人民币汇率（1 HKD = X CNY）
        liquidity_discount:     上市投资流动性折扣（如 0.8）
        pe_scenarios:           三档PE，默认 {保守:20, 中性:25, 乐观:30}
    """
    if pe_scenarios is None:
        pe_scenarios = {"保守": 20, "中性": 25, "乐观": 30}

    # 1. 经营资产价值
    operating_net_profit = operating_profit * (1 - effective_tax_rate)
    eps_operating = operating_net_profit / shares_outstanding if shares_outstanding else 0

    # 2. 投资资产价值与净现金
    listed_invest_discounted = listed_invest_value * liquidity_discount
    total_invest_value = listed_invest_discounted + unlisted_invest_value + net_cash
    eps_invest = total_invest_value / shares_outstanding if shares_outstanding else 0

    # 3. 当前股价换算
    current_price_cny = current_price_hkd * hkd_cny_rate

    # 4. 三档估值
    scenarios = {}
    for label, pe in pe_scenarios.items():
        fair_value_cny = eps_operating * pe + eps_invest
        fair_value_hkd = fair_value_cny / hkd_cny_rate if hkd_cny_rate else 0
        forward_pe = (
            (current_price_cny - eps_invest) / eps_operating
            if eps_operating
            else 0
        )
        margin_of_safety = (
            (fair_value_cny - current_price_cny) / fair_value_cny
            if fair_value_cny
            else 0
        )
        scenarios[label] = {
            "pe": pe,
            "fair_value_cny": round(fair_value_cny, 2),
            "fair_value_hkd": round(fair_value_hkd, 2),
            "forward_pe": round(forward_pe, 2),
            "margin_of_safety": round(margin_of_safety, 4),
            "margin_of_safety_pct": f"{margin_of_safety * 100:.1f}%",
        }

    # 5. 估值判断（基于中性档）
    neutral = scenarios.get("中性", {})
    neutral_mos = neutral.get("margin_of_safety", 0)
    if neutral_mos > 0.15:
        verdict = "低估"
    elif neutral_mos > -0.10:
        verdict = "合理"
    else:
        verdict = "高估"

    return {
        "inputs": {
            "operating_profit": operating_profit,
            "effective_tax_rate": effective_tax_rate,
            "effective_tax_rate_pct": f"{effective_tax_rate * 100:.1f}%",
            "shares_outstanding": shares_outstanding,
            "listed_invest_value": listed_invest_value,
            "unlisted_invest_value": unlisted_invest_value,
            "net_cash": net_cash,
            "current_price_hkd": current_price_hkd,
            "current_price_cny": round(current_price_cny, 2),
            "hkd_cny_rate": hkd_cny_rate,
            "liquidity_discount": liquidity_discount,
        },
        "operating_net_profit": round(operating_net_profit, 2),
        "eps_operating": round(eps_operating, 2),
        "listed_invest_discounted": round(listed_invest_discounted, 2),
        "total_invest_value": round(total_invest_value, 2),
        "eps_invest": round(eps_invest, 2),
        "scenarios": scenarios,
        "verdict": verdict,
        "neutral_margin_of_safety": neutral_mos,
    }
