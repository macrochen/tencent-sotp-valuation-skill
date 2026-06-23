#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
实时市场数据抓取模块 —— 东方财富 push2 API。

抓取腾讯控股（HK 0700）的实时股价、总市值、总股本、PE(TTM)、PB，
以及港币兑人民币汇率。
"""

import datetime as dt
import json
import subprocess
from typing import Any
from zoneinfo import ZoneInfo

import httpx

# 腾讯控股东方财富 secid
TENCENT_SECID = "116.00700"

# 东方财富行情字段
EASTMONEY_FIELDS = [
    "f43",   # 最新价
    "f44",   # 最高
    "f45",   # 最低
    "f46",   # 开盘
    "f57",   # 代码
    "f58",   # 名称
    "f84",   # 总股本
    "f85",   # 流通股本
    "f116",  # 总市值
    "f117",  # 流通市值
    "f162",  # PE(TTM)
    "f167",  # PB
    "f169",  # 涨跌额
    "f170",  # 涨跌幅
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json,text/plain,*/*",
    "Referer": "https://quote.eastmoney.com/",
    "Connection": "close",
}


def fetch_quote(secid: str) -> dict[str, Any]:
    """从腾讯财经获取行情数据。secid 现为备用，固定抓取 hk00700"""
    url = "https://qt.gtimg.cn/q=hk00700"
    client = httpx.Client(headers=HEADERS, timeout=15.0, follow_redirects=True, trust_env=False)
    try:
        resp = client.get(url)
        resp.raise_for_status()
        text = resp.text
        if "v_hk00700" in text:
            data_str = text.split("=")[1].strip(" \";\n")
            parts = data_str.split("~")
            return {
                "f58": parts[1],          # 名称
                "f43": parts[3],          # 最新价 (原值，不除以1000)
                "f169": parts[31],        # 涨跌额
                "f170": parts[32],        # 涨跌幅
                "f162": parts[39],        # PE(TTM)
                "f167": parts[43],        # PB
                "f116": parts[44],        # 总市值(亿港元)，后续解析要注意单位
                "f84": parts[69],         # 总股本(股)
            }
    except Exception as e:
        print(f"Tencent API fetch failed: {e}")
    finally:
        client.close()

    # 兜底
    raise RuntimeError(f"无法从腾讯财经获取行情数据 (hk00700)")


def fetch_hkd_cny_rate() -> float:
    """获取港币兑人民币汇率（1 HKD = X CNY）。"""
    url = "https://hq.sinajs.cn/list=fx_shkdcny"
    headers = dict(HEADERS)
    headers["Referer"] = "https://finance.sina.com.cn/"
    
    try:
        client = httpx.Client(headers=headers, timeout=15.0, follow_redirects=True, trust_env=False)
        resp = client.get(url)
        resp.raise_for_status()
        text = resp.text
        client.close()
        
        if "hq_str_fx_shkdcny" in text:
            data_str = text.split("=\"")[1].split("\";")[0]
            if data_str:
                parts = data_str.split(",")
                rate = float(parts[1])
                return round(rate, 4)
    except Exception as e:
        print(f"Sina API fetch failed: {e}")

    # 最终默认值
    return 0.91


# 最近已知行情数据（网络不可用时的回退值，应定期更新）
FALLBACK_SNAPSHOT = {
    "current_price": 433.0,          # 港元
    "shares_outstanding_yi": 91.08,   # 亿股（2024年回购后）
    "hkd_cny_rate": 0.91,
    "trailing_pe": None,
    "price_to_book": 3.09,
}


def fetch_tencent_snapshot() -> dict[str, Any]:
    """抓取腾讯实时行情快照 + 港币人民币汇率。

    返回字段：
        generated_at:         抓取时间（UTC ISO）
        stock_name:           股票名称
        stock_code:           股票代码
        currency:             交易货币 (HKD)
        current_price:        最新股价（港元）
        market_cap:           总市值（港元）
        shares_outstanding:   总股本（股）
        trailing_pe:          PE(TTM)
        price_to_book:        PB
        hkd_cny_rate:         港币人民币汇率
        source:               数据来源
    """
    generated_at = dt.datetime.now(dt.timezone.utc)

    try:
        quote = fetch_quote(TENCENT_SECID)
    except Exception as exc:
        print(f"[fetch_market_data] 实时行情抓取失败 ({exc})，使用回退值")
        return _build_fallback_snapshot(generated_at)

    current_price = float(quote["f43"]) if quote.get("f43") else None
    market_cap = float(quote["f116"]) * 1e8 if quote.get("f116") else None
    shares_outstanding = float(quote["f84"]) if quote.get("f84") else None
    trailing_pe = float(quote["f162"]) if quote.get("f162") else None
    
    try:
        price_to_book = float(quote["f167"]) if quote.get("f167") else None
    except ValueError:
        price_to_book = None
        
    price_change = float(quote["f169"]) if quote.get("f169") else None
    price_change_pct = float(quote["f170"]) if quote.get("f170") else None

    hkd_cny_rate = fetch_hkd_cny_rate()

    # 总市值换算为港元（东方财富返回的市值单位与市场一致，港股为港元）
    # 总股本单位为股
    # 为方便后续计算，将总股本转换为亿股
    shares_in_yi = shares_outstanding / 1e8 if shares_outstanding else None

    # 如果关键数据缺失，用回退值补
    if current_price is None:
        current_price = FALLBACK_SNAPSHOT["current_price"]
    if shares_in_yi is None:
        shares_in_yi = FALLBACK_SNAPSHOT["shares_outstanding_yi"]
        shares_outstanding = shares_in_yi * 1e8
    if hkd_cny_rate is None or hkd_cny_rate == 0:
        hkd_cny_rate = FALLBACK_SNAPSHOT["hkd_cny_rate"]

    snapshot = {
        "generated_at": generated_at.isoformat(),
        "generated_at_local": generated_at.astimezone(ZoneInfo("Asia/Hong_Kong")).isoformat(),
        "stock_name": quote.get("f58") or "腾讯控股",
        "stock_code": "00700",
        "currency": "HKD",
        "current_price": current_price,
        "price_change": price_change,
        "price_change_percent": price_change_pct,
        "market_cap": market_cap,
        "market_cap_yi_hkd": round(market_cap / 1e8, 2) if market_cap else None,
        "shares_outstanding": shares_outstanding,
        "shares_outstanding_yi": round(shares_in_yi, 4) if shares_in_yi else None,
        "trailing_pe": trailing_pe,
        "price_to_book": price_to_book,
        "hkd_cny_rate": hkd_cny_rate,
        "source": "腾讯财经 / 新浪财经 API",
        "source_url": "https://quote.eastmoney.com/hk/00700.html",
    }

    return snapshot


def _build_fallback_snapshot(generated_at: dt.datetime) -> dict[str, Any]:
    """网络不可用时，使用回退值构建行情快照。"""
    price = FALLBACK_SNAPSHOT["current_price"]
    shares_yi = FALLBACK_SNAPSHOT["shares_outstanding_yi"]
    shares = shares_yi * 1e8
    market_cap = price * shares  # 港元

    return {
        "generated_at": generated_at.isoformat(),
        "generated_at_local": generated_at.astimezone(ZoneInfo("Asia/Hong_Kong")).isoformat(),
        "stock_name": "腾讯控股",
        "stock_code": "00700",
        "currency": "HKD",
        "current_price": price,
        "price_change": None,
        "price_change_percent": None,
        "market_cap": market_cap,
        "market_cap_yi_hkd": round(market_cap / 1e8, 2),
        "shares_outstanding": shares,
        "shares_outstanding_yi": shares_yi,
        "trailing_pe": FALLBACK_SNAPSHOT["trailing_pe"],
        "price_to_book": FALLBACK_SNAPSHOT["price_to_book"],
        "hkd_cny_rate": FALLBACK_SNAPSHOT["hkd_cny_rate"],
        "source": "回退值（网络不可用，数据可能不是最新）",
        "source_url": "https://quote.eastmoney.com/hk/00700.html",
        "fallback_warning": "⚠️ 实时行情抓取失败，使用回退值。股价和股本数据可能不是最新，建议在网络可用时重新运行。",
    }


if __name__ == "__main__":
    snapshot = fetch_tencent_snapshot()
    print(json.dumps(snapshot, ensure_ascii=False, indent=2))
