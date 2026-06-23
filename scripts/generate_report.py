#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
估值报告生成模块 —— 输出结构化 Markdown 估值报告。
"""

import datetime as dt
from typing import Any
from zoneinfo import ZoneInfo


def _fmt(value: Any, suffix: str = "", decimals: int = 2) -> str:
    """格式化数值。"""
    if value is None:
        return "N/A"
    if isinstance(value, (int, float)):
        if decimals == 0:
            return f"{value:,.0f}{suffix}"
        return f"{value:,.{decimals}f}{suffix}"
    return str(value) + suffix


def _fmt_pct(value: Any) -> str:
    """格式化百分比。"""
    if value is None:
        return "N/A"
    if isinstance(value, (int, float)):
        return f"{value * 100:.1f}%"
    return str(value)


def generate_report(
    market_data: dict[str, Any],
    financials: dict[str, Any] | None,
    valuation: dict[str, Any],
    params: dict[str, Any],
    used_baseline: bool = False,
) -> str:
    """生成 Markdown 估值报告。

    参数：
        market_data:   实时行情快照
        financials:    财报数据（可能为 None，表示使用基线）
        valuation:     估值计算结果
        params:        运行参数（pe, discount, fx 等）
        used_baseline: 是否使用了回退基线
    """
    now_local = dt.datetime.now(ZoneInfo("Asia/Shanghai"))
    inputs = valuation["inputs"]
    scenarios = valuation["scenarios"]
    verdict = valuation["verdict"]

    # 判断数据来源描述
    if used_baseline:
        data_source_note = (
            "⚠️ 财报数据自动抓取失败或不完整，已使用 `references/tencent-financials-baseline.md` 中的回退基线数据。"
            "建议人工核实最新财报后重新运行。"
        )
        fin_source = "回退基线（references/tencent-financials-baseline.md）"
    else:
        data_source_note = "财报数据从腾讯官方业绩公告 PDF 自动提取。"
        fin_source = f"{financials.get('source', 'Official PDF')}（{financials.get('data_period', '未知')}）"

    # 中性档数据
    neutral = scenarios.get("中性", {})
    conservative = scenarios.get("保守", {})
    optimistic = scenarios.get("乐观", {})

    lines = [
        "# 腾讯控股（HK 0700）估值报告",
        "",
        f"> 估值时点：{now_local.strftime('%Y-%m-%d %H:%M')} (CST)",
        "> 方法论：巴菲特式分部估值（经营盈利×(1-税率)×PE + 投资组合价值）",
        "",
        "## 一句话结论",
        "",
        f"当前股价 **{_fmt(market_data.get('current_price'))} 港元**，"
        f"中性合理价值 **{_fmt(neutral.get('fair_value_hkd'))} 港元**，"
        f"安全边际 **{neutral.get('margin_of_safety_pct', 'N/A')}**，"
        f"处于 **{verdict}** 区间。",
        "",
        "## 核心估值结果",
        "",
        "| 情景 | 合理PE | 合理股价(港元) | 合理股价(人民币) | 前瞻市盈率 | 安全边际 |",
        "|------|--------|---------------|-----------------|-----------|---------|",
        f"| 保守 | {_fmt(conservative.get('pe'), 'x', 0)} | {_fmt(conservative.get('fair_value_hkd'))} | {_fmt(conservative.get('fair_value_cny'))} | {_fmt(conservative.get('forward_pe'))} | {conservative.get('margin_of_safety_pct', 'N/A')} |",
        f"| 中性 | {_fmt(neutral.get('pe'), 'x', 0)} | {_fmt(neutral.get('fair_value_hkd'))} | {_fmt(neutral.get('fair_value_cny'))} | {_fmt(neutral.get('forward_pe'))} | {neutral.get('margin_of_safety_pct', 'N/A')} |",
        f"| 乐观 | {_fmt(optimistic.get('pe'), 'x', 0)} | {_fmt(optimistic.get('fair_value_hkd'))} | {_fmt(optimistic.get('fair_value_cny'))} | {_fmt(optimistic.get('forward_pe'))} | {optimistic.get('margin_of_safety_pct', 'N/A')} |",
        "",
        "## 估值参数",
        "",
        "| 参数 | 数值 | 来源 |",
        "|------|------|------|",
        f"| 经营盈利 | {_fmt(inputs.get('operating_profit'))} 亿元 | {fin_source} |",
        f"| 实际所得税率 | {inputs.get('effective_tax_rate_pct', 'N/A')} | {fin_source} |",
        f"| 总股本 | {_fmt(inputs.get('shares_outstanding'), ' 亿股')} | 东方财富实时 |",
        f"| 上市投资公允价值 | {_fmt(inputs.get('listed_invest_value'))} 亿元 | {fin_source} |",
        f"| 非上市投资账面价值 | {_fmt(inputs.get('unlisted_invest_value'))} 亿元 | {fin_source} |",
        f"| 净现金 | {_fmt(inputs.get('net_cash'))} 亿元 | {fin_source} |",
        f"| 流动性折扣 | {params.get('liquidity_discount', 0.8)} | 文章设定 |",
        f"| 港币人民币汇率 | {inputs.get('hkd_cny_rate', 'N/A')} | 东方财富实时 |",
        f"| 当前股价 | {_fmt(inputs.get('current_price_hkd'))} 港元 | 东方财富实时 |",
        f"| 财报数据期 | {financials.get('data_period', 'N/A') if financials else 'N/A'} | - |",
        "",
        "## 估值计算过程",
        "",
        "### 1. 经营资产价值",
        "",
        f"- 税后经营净利润 = 经营盈利 × (1 - 税率) = {_fmt(inputs.get('operating_profit'))} × (1 - {inputs.get('effective_tax_rate_pct', 'N/A')}) = **{_fmt(valuation.get('operating_net_profit'))} 亿元**",
        f"- 每股税后经营净利润 = {_fmt(valuation.get('operating_net_profit'))} / {_fmt(inputs.get('shares_outstanding'))} = **{_fmt(valuation.get('eps_operating'))} 元/股**",
        f"- 中性经营资产价值 = {_fmt(valuation.get('eps_operating'))} × 25 = **{_fmt(neutral.get('fair_value_cny', 0) - valuation.get('eps_invest', 0)) if neutral.get('fair_value_cny') else 'N/A'} 元/股**",
        "",
        "### 2. 投资资产价值",
        "",
        f"- 上市投资（打8折）= {_fmt(inputs.get('listed_invest_value'))} × {params.get('liquidity_discount', 0.8)} = **{_fmt(valuation.get('listed_invest_discounted'))} 亿元**",
        f"- 非上市投资（按成本）= **{_fmt(inputs.get('unlisted_invest_value'))} 亿元**",
        f"- 净现金 = **{_fmt(inputs.get('net_cash'))} 亿元**",
        f"- 投资组合总价值 = **{_fmt(valuation.get('total_invest_value'))} 亿元**",
        f"- 每股投资价值 = {_fmt(valuation.get('total_invest_value'))} / {_fmt(inputs.get('shares_outstanding'))} = **{_fmt(valuation.get('eps_invest'))} 元/股**",
        "",
        "### 3. 合理价值（中性档）",
        "",
        f"- 合理股价(人民币) = {_fmt(valuation.get('eps_operating'))} × 25 + {_fmt(valuation.get('eps_invest'))} = **{_fmt(neutral.get('fair_value_cny'))} 元/股**",
        f"- 合理股价(港元) = {_fmt(neutral.get('fair_value_cny'))} / {inputs.get('hkd_cny_rate', 'N/A')} = **{_fmt(neutral.get('fair_value_hkd'))} 港元/股**",
        "",
        "### 4. 前瞻市盈率与安全边际",
        "",
        f"- 前瞻市盈率 = (当前股价(人民币) - 每股投资价值) / 每股经营净利润 = ({_fmt(inputs.get('current_price_cny'))} - {_fmt(valuation.get('eps_invest'))}) / {_fmt(valuation.get('eps_operating'))} = **{_fmt(neutral.get('forward_pe'))} 倍**",
        f"- 安全边际 = (合理股价 - 当前股价) / 合理股价 = ({_fmt(neutral.get('fair_value_cny'))} - {_fmt(inputs.get('current_price_cny'))}) / {_fmt(neutral.get('fair_value_cny'))} = **{neutral.get('margin_of_safety_pct', 'N/A')}**",
        "",
        "## 市场行情快照",
        "",
        f"- 抓取时间：{market_data.get('generated_at_local', 'N/A')}",
        f"- 股票：{market_data.get('stock_name', '腾讯控股')} ({market_data.get('stock_code', '00700')})",
        f"- 最新股价：{_fmt(market_data.get('current_price'))} 港元",
        f"- 涨跌幅：{_fmt(market_data.get('price_change_percent'))}%",
        f"- 总市值：{_fmt(market_data.get('market_cap_yi_hkd'))} 亿港元",
        f"- 总股本：{_fmt(market_data.get('shares_outstanding_yi'), ' 亿股')}",
        f"- PE(TTM)：{_fmt(market_data.get('trailing_pe'))}",
        f"- PB：{_fmt(market_data.get('price_to_book'))}",
        f"- 港币人民币汇率：{market_data.get('hkd_cny_rate', 'N/A')}",
        f"- 数据来源：{market_data.get('source', 'N/A')}",
        "",
        "## 数据来源与时效性",
        "",
        f"- 行情数据：{market_data.get('source', 'N/A')}，抓取时点 {market_data.get('generated_at_local', 'N/A')}",
        f"- 财报数据：{fin_source}",
        f"- 财报数据期：{financials.get('data_period', 'N/A') if financials else 'N/A'}",
    ]

    if used_baseline:
        lines.extend([
            "",
            f"**{data_source_note}**",
        ])

    lines.extend([
        "",
        "## 风险提示",
        "",
        "- 本估值基于历史财报数据和实时行情，**不构成投资建议**",
        "- 投资资产公允价值随中概股股价波动较大，财报数据有滞后性",
        "- 合理PE为主观设定，应结合市场利率环境和行业前景调整",
        "- 经营盈利新版口径自 2023Q4 起调整，历史数据不可直接对比",
        "- 非上市投资按账面成本计价，可能存在低估或高估",
        "",
        "## 方法论参考",
        "",
        "- 巴菲特 1995 年致股东信（伯克希尔估值方式）",
        "- 《用巴菲特的方式给腾讯估值-进阶篇》",
        "- 详见 `references/valuation-methodology.md`",
        "",
    ])

    return "\n".join(lines)
