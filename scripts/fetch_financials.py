#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
财报数据抓取模块 —— 腾讯官方 PDF 解析。

从腾讯投资者关系页面下载最新的业绩公告 PDF，
提取核心财务指标（收入、利润、税费、现金流、债务、投资公允价值等）。
"""

import datetime as dt
import json
import sys
from typing import Any
from fetch_pdf_investments import fetch_all

def fetch_tencent_financials() -> dict[str, Any] | None:
    """获取腾讯财报数据。
    
    优先从官方 PDF 中提取，若失败则返回 None，由 run.py 回退到基线数据。
    """
    print("[fetch_financials] 开始从官方 PDF 抓取腾讯财报数据...")
    
    try:
        pdf_data = fetch_all()
    except Exception as exc:
        print(f"[fetch_financials] PDF 提取发生异常: {exc}")
        return None

    if not pdf_data:
        print("[fetch_financials] 未能成功提取 PDF 数据")
        return None

    # 计算实际所得税率 (Income Tax / Profit Before Tax)
    tax_yi = pdf_data.get("income_tax_yi")
    pretax_yi = pdf_data.get("profit_before_tax_yi")
    
    effective_tax_rate = None
    if tax_yi is not None and pretax_yi is not None and pretax_yi != 0:
        # 税费在财报中一般已取绝对值，但安全起见再取绝对值
        effective_tax_rate = abs(tax_yi) / abs(pretax_yi)

    if effective_tax_rate is None:
        print("[fetch_financials] 未能计算实际所得税率，使用默认值 20%")
        effective_tax_rate = 0.20

    # 计算净现金 (Net Cash = Cash + Deposits - Borrowings - Notes Payable)
    cash = pdf_data.get("cash_and_equivalents_yi", 0) or 0
    deposits = pdf_data.get("term_deposits_yi", 0) or 0
    borrowings = pdf_data.get("borrowings_yi", 0) or 0
    notes = pdf_data.get("notes_payable_yi", 0) or 0
    
    net_cash_yi = cash + deposits - borrowings - notes

    result = {
        "operating_profit_yi": pdf_data.get("operating_profit_yi"),
        "effective_tax_rate": round(effective_tax_rate, 4),
        "effective_tax_rate_pct": f"{effective_tax_rate * 100:.1f}%",
        "listed_invest_value_yi": pdf_data.get("listed_invest_value_yi"),
        "unlisted_invest_value_yi": pdf_data.get("unlisted_invest_value_yi"),
        "net_cash_yi": round(net_cash_yi, 2),
        "data_period": f"{pdf_data.get('period_type', '未知')} (年化乘数: {pdf_data.get('multiplier', 1.0)})",
        "pdf_raw_data": pdf_data,
        "fetched_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "source": pdf_data.get("source", "Official PDF"),
    }

    # 检查关键数据是否完整
    missing = []
    if result["operating_profit_yi"] is None:
        missing.append("经营盈利")
    if result["listed_invest_value_yi"] is None:
        missing.append("上市投资公允价值")

    if missing:
        result["missing_fields"] = missing
        print(f"[fetch_financials] 以下字段需使用基线数据: {missing}")

    return result

if __name__ == "__main__":
    data = fetch_tencent_financials()
    if data:
        print(json.dumps(data, ensure_ascii=False, indent=2, default=str))
    else:
        print("财报数据抓取失败")
