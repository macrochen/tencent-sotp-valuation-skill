#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
腾讯估值 Skill 主入口。

用法：
    ~/.agents/skills/tencent-sotp-valuation-skill/.venv/bin/python scripts/run.py [选项]

选项：
    --pe 25              覆盖中性合理PE
    --discount 0.8       覆盖上市投资流动性折扣
    --fx 0.91            覆盖港币人民币汇率
    --output <path>      指定输出路径
    --baseline-only      跳过自动抓取，强制使用回退基线数据
"""

import argparse
import datetime as dt
import json
import os
import re
import sys
from zoneinfo import ZoneInfo

# ---- venv 自举 ----
SKILL_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VENV_PYTHON = os.path.join(SKILL_ROOT, ".venv", "bin", "python")

if not os.path.exists(VENV_PYTHON):
    print("错误：未找到 .venv，请先运行安装脚本：")
    print("  bash ~/.agents/skills/tencent-sotp-valuation-skill/install.sh")
    sys.exit(1)

# 确保使用 .venv 的 Python（用 realpath 比较，避免符号链接导致无限 re-exec）
if os.path.realpath(sys.executable) != os.path.realpath(VENV_PYTHON):
    os.execv(VENV_PYTHON, [VENV_PYTHON] + sys.argv)

# 将 scripts 目录加入 path
sys.path.insert(0, os.path.join(SKILL_ROOT, "scripts"))

from fetch_market_data import fetch_tencent_snapshot
from fetch_financials import fetch_tencent_financials
from calculate_valuation import calculate_valuation
from generate_report import generate_report


# ---------- 回退基线数据 ----------

BASELINE_DATA = {
    "operating_profit_yi": 2415.62,    # 2025 全年实际（akshare 2025-12-31）
    "effective_tax_rate": 0.171,       # 2025 实际所得税率（akshare：474.48/2772.49）
    "effective_tax_rate_pct": "17.1%",
    "listed_invest_value_yi": 8919.0,   # 2024Q2 末上市投资公允价值（文章数据）
    "unlisted_invest_value_yi": 0.0,    # 暂无精确数据
    "data_period": "2025年报（回退基线，akshare 2025-12-31）",
    "source": "references/tencent-financials-baseline.md",
}


def parse_baseline_from_references() -> dict:
    """从 references/tencent-financials-baseline.md 解析基线数据。"""
    baseline_path = os.path.join(SKILL_ROOT, "references", "tencent-financials-baseline.md")
    try:
        with open(baseline_path, "r", encoding="utf-8") as f:
            content = f.read()

        result = dict(BASELINE_DATA)

        # 尝试解析表格中的数值
        # 经营盈利
        m = re.search(r"经营盈利.*?~?\s*([\d.]+)\s*亿元", content)
        if m:
            result["operating_profit_yi"] = float(m.group(1))

        # 上市投资公允价值
        m = re.search(r"上市投资公允价值.*?([\d.]+)\s*亿元", content)
        if m:
            result["listed_invest_value_yi"] = float(m.group(1))

        # 所得税率
        m = re.search(r"实际所得税率.*?~?([\d.]+)%", content)
        if m:
            rate = float(m.group(1)) / 100
            result["effective_tax_rate"] = rate
            result["effective_tax_rate_pct"] = f"{rate*100:.1f}%"

        return result

    except Exception as exc:
        print(f"[run] 解析基线数据失败，使用内置默认值: {exc}")
        return dict(BASELINE_DATA)


def main():
    parser = argparse.ArgumentParser(description="腾讯控股巴菲特式分部估值")
    parser.add_argument("--pe", type=int, default=25, help="中性合理PE（默认25）")
    parser.add_argument("--discount", type=float, default=0.8, help="上市投资流动性折扣（默认0.8）")
    parser.add_argument("--fx", type=float, default=None, help="港币人民币汇率（默认实时抓取）")
    parser.add_argument("--output", type=str, default=None, help="输出路径")
    parser.add_argument("--baseline-only", action="store_true", help="强制使用回退基线数据")
    args = parser.parse_args()

    print("=" * 60)
    print("腾讯控股（HK 0700）巴菲特式分部估值")
    print("=" * 60)

    # 1. 抓取实时市场数据
    print("\n[1/4] 抓取实时市场数据...")
    try:
        market_data = fetch_tencent_snapshot()
        print(f"  股价: {market_data.get('current_price')} 港元")
        print(f"  总市值: {market_data.get('market_cap_yi_hkd')} 亿港元")
        print(f"  总股本: {market_data.get('shares_outstanding_yi')} 亿股")
        print(f"  PE(TTM): {market_data.get('trailing_pe')}")
        print(f"  港币人民币汇率: {market_data.get('hkd_cny_rate')}")
    except Exception as exc:
        print(f"错误：市场数据抓取失败: {exc}")
        sys.exit(1)

    # 2. 抓取财报数据
    print("\n[2/4] 抓取财报数据...")
    used_baseline = False
    financials = None

    if not args.baseline_only:
        try:
            financials = fetch_tencent_financials()
            if financials:
                print(f"  经营盈利: {financials.get('operating_profit_yi')} 亿元")
                print(f"  实际所得税率: {financials.get('effective_tax_rate_pct')}")
                print(f"  上市投资: {financials.get('listed_invest_value_yi')} 亿元")
                print(f"  非上市投资: {financials.get('unlisted_invest_value_yi')} 亿元")
                print(f"  数据期: {financials.get('data_period')}")

                # 如果经营盈利也缺失，才算完全失败
                if financials.get("operating_profit_yi") is None:
                    print("  ⚠️ 经营盈利缺失，使用回退基线")
                    used_baseline = True
                else:
                    # 经营盈利已获取，仅投资数据可能缺失 → 合并基线
                    missing = financials.get("missing_fields", [])
                    if missing:
                        print(f"  ⚠️ 部分数据缺失: {missing}，将合并使用回退基线")
            else:
                print("  ⚠️ 财报数据抓取失败，使用回退基线")
                used_baseline = True
        except Exception as exc:
            print(f"  ⚠️ 财报数据抓取异常: {exc}，使用回退基线")
            used_baseline = True
    else:
        print("  跳过自动抓取（--baseline-only），使用回退基线")
        used_baseline = True

    # 合并基线数据：已抓取的保留，缺失的用基线补
    baseline = parse_baseline_from_references()
    if financials is None:
        financials = baseline
        used_baseline = True
    else:
        # 逐字段合并：akshare 抓到的优先，缺失的用基线补
        for key in ["operating_profit_yi", "effective_tax_rate", "effective_tax_rate_pct",
                     "listed_invest_value_yi", "unlisted_invest_value_yi", "net_cash_yi", "data_period"]:
            if financials.get(key) is None:
                financials[key] = baseline.get(key)
                print(f"  ⚠️ {key} 使用基线数据: {baseline.get(key)}")

    # 3. 计算估值
    print("\n[3/4] 计算估值...")

    operating_profit = financials.get("operating_profit_yi", 2042.0)
    effective_tax_rate = financials.get("effective_tax_rate", 0.20)
    shares_outstanding = market_data.get("shares_outstanding_yi", 92.8)
    listed_invest = financials.get("listed_invest_value_yi", 8919.0)
    unlisted_invest = financials.get("unlisted_invest_value_yi", 0.0)
    net_cash = financials.get("net_cash_yi", 0.0)
    current_price_hkd = market_data.get("current_price", 400.0)
    hkd_cny_rate = args.fx if args.fx else market_data.get("hkd_cny_rate", 0.91)

    pe_scenarios = {
        "保守": max(args.pe - 5, 10),
        "中性": args.pe,
        "乐观": args.pe + 5,
    }

    valuation = calculate_valuation(
        operating_profit=operating_profit,
        effective_tax_rate=effective_tax_rate,
        shares_outstanding=shares_outstanding,
        listed_invest_value=listed_invest,
        unlisted_invest_value=unlisted_invest,
        net_cash=net_cash,
        current_price_hkd=current_price_hkd,
        hkd_cny_rate=hkd_cny_rate,
        liquidity_discount=args.discount,
        pe_scenarios=pe_scenarios,
    )

    params = {
        "pe": args.pe,
        "liquidity_discount": args.discount,
        "fx": hkd_cny_rate,
    }

    print(f"  税后经营净利润: {valuation['operating_net_profit']} 亿元")
    print(f"  每股经营净利润: {valuation['eps_operating']} 元/股")
    print(f"  每股投资价值: {valuation['eps_invest']} 元/股")
    for label, scenario in valuation["scenarios"].items():
        print(f"  {label} (PE={scenario['pe']}): 合理股价 {scenario['fair_value_hkd']} 港元, 安全边际 {scenario['margin_of_safety_pct']}")
    print(f"  估值判断: {valuation['verdict']}")

    # 4. 生成报告
    print("\n[4/4] 生成报告...")

    report_md = generate_report(
        market_data=market_data,
        financials=financials,
        valuation=valuation,
        params=params,
        used_baseline=used_baseline,
    )

    # 输出路径（只输出到 ~/outputs/ 或指定路径）
    today = dt.datetime.now().strftime("%Y-%m-%d")
    default_output = os.path.expanduser(
        f"~/outputs/tencent-sotp-valuation-skill/{today}-腾讯估值"
    )
    output_dir = args.output or default_output
    try:
        os.makedirs(output_dir, exist_ok=True)
    except (PermissionError, OSError) as e:
        print(f"  ⚠️ 创建输出目录失败: {output_dir}")
        print(f"  错误信息: {e}")
        sys.exit(1)

    report_path = os.path.join(output_dir, "00-估值报告.md")
    data_path = os.path.join(output_dir, "01-原始数据.json")

    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_md)

    raw_data = {
        "market_data": market_data,
        "financials": financials,
        "valuation": valuation,
        "params": params,
        "used_baseline": used_baseline,
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
    }
    with open(data_path, "w", encoding="utf-8") as f:
        json.dump(raw_data, f, ensure_ascii=False, indent=2, default=str)

    print(f"\n报告已生成: {report_path}")
    print(f"原始数据: {data_path}")
    print(f"\n{'=' * 60}")
    print(f"结论: 当前股价 {current_price_hkd} 港元, {valuation['verdict']}")
    neutral = valuation["scenarios"]["中性"]
    print(f"中性合理价值: {neutral['fair_value_hkd']} 港元, 安全边际 {neutral['margin_of_safety_pct']}")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()
