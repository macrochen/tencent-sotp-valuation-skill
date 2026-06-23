#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import httpx
from bs4 import BeautifulSoup
import fitz
import re
import datetime as dt

def parse_number(s):
    """提取带有逗号、负号、括号的数值，返回绝对值的 int（单位：百万）"""
    s = s.strip()
    if not s:
        return None
    m = re.match(r"^-?\s*\(?([0-9,]+)\)?\s*$", s)
    if m:
        num_str = m.group(1).replace(",", "")
        return int(num_str)
    return None

def get_first_value_after(text_lines, keyword, min_val=1000):
    """在文本行中查找 keyword，返回紧随其后的第一个合理数值"""
    for j, line in enumerate(text_lines):
        if keyword in line:
            for k in range(j + 1, min(len(text_lines), j + 8)):
                val = parse_number(text_lines[k])
                if val is not None and val > min_val:
                    return val
    return None

def extract_financials_from_pdf(pdf_url):
    print(f"[fetch_pdf] 正在下载 PDF: {pdf_url}")
    client = httpx.Client(trust_env=False, verify=False)
    resp = client.get(pdf_url, timeout=30)
    
    doc = fitz.open(stream=resp.content, filetype="pdf")
    text_lines = []
    text_content = ""
    # 只需解析前 50 页（通常摘要和财务报表都在最前面）
    for i in range(min(50, len(doc))):
        page_text = doc[i].get_text("text")
        text_lines.extend(page_text.split('\n'))
        text_content += page_text

    # 获取期数类型，用于年化计算
    period_str = ""
    multiplier = 1.0
    if "止三個月" in text_content or "第一季" in text_content:
        period_str = "Q1 (3个月)"
        multiplier = 4.0
    elif "止六個月" in text_content or "中期" in text_content:
        period_str = "H1 (6个月)"
        multiplier = 2.0
    elif "止九個月" in text_content or "第三季" in text_content:
        period_str = "Q3 (9个月)"
        multiplier = 4.0 / 3.0
    else:
        period_str = "FY (全年)"
        multiplier = 1.0

    print(f"[fetch_pdf] 检测到财报周期: {period_str}, 利润表年化乘数: {multiplier:.2f}")

    # 1. 资产负债表与利润表提取（基础单位：百万元 -> 我们转换为亿元，即 / 100）
    revenue_raw = get_first_value_after(text_lines, "收入")
    op_profit_raw = get_first_value_after(text_lines, "經營盈利")
    pretax_profit_raw = get_first_value_after(text_lines, "除稅前盈利")
    tax_raw = get_first_value_after(text_lines, "所得稅開支")
    
    cash_raw = get_first_value_after(text_lines, "現金及現金等價物")
    deposits_raw = get_first_value_after(text_lines, "定期存款及其他")
    borrowings_raw = get_first_value_after(text_lines, "借款")
    notes_raw = get_first_value_after(text_lines, "應付票據")

    # 2. 投资公允价值提取（正则表达式，原文单位通常直接是 亿元）
    # e.g., 於上市投資公司...公允價值為人民幣5,471 億元
    listed_invest_yi = None
    m1 = re.search(r"於上市投資公司.*?公允價值為人民幣([0-9,]+)\s*億元", text_content.replace("\n", ""))
    if m1:
        listed_invest_yi = float(m1.group(1).replace(",", ""))
    
    unlisted_invest_yi = None
    m2 = re.search(r"於非上市投資公司.*?賬面價值為人民幣([0-9,]+)\s*億元", text_content.replace("\n", ""))
    if m2:
        unlisted_invest_yi = float(m2.group(1).replace(",", ""))

    # 转换为 亿元，并处理年化
    def to_yi_annualized(val_million):
        if val_million is None: return None
        return round((val_million / 100.0) * multiplier, 2)
    
    def to_yi(val_million):
        if val_million is None: return None
        return round(val_million / 100.0, 2)

    result = {
        "period_type": period_str,
        "multiplier": multiplier,
        "revenue_yi": to_yi_annualized(revenue_raw),
        "operating_profit_yi": to_yi_annualized(op_profit_raw),
        "profit_before_tax_yi": to_yi_annualized(pretax_profit_raw),
        "income_tax_yi": to_yi_annualized(tax_raw),
        "cash_and_equivalents_yi": to_yi(cash_raw),
        "term_deposits_yi": to_yi(deposits_raw),
        "borrowings_yi": to_yi(borrowings_raw),
        "notes_payable_yi": to_yi(notes_raw),
        "listed_invest_value_yi": listed_invest_yi,
        "unlisted_invest_value_yi": unlisted_invest_yi,
        "source": f"Official PDF ({pdf_url})"
    }
    
    return result

def get_latest_tencent_pdf_url():
    """解析腾讯 IR 页面获取最新业绩公告 PDF 链接"""
    url = "https://www.tencent.com/zh-cn/investors.html"
    print(f"[fetch_pdf] 请求腾讯投资者关系页面: {url}")
    client = httpx.Client(trust_env=False, verify=False)
    resp = client.get(url, timeout=15)
    soup = BeautifulSoup(resp.text, "html.parser")

    target_url = None
    for a in soup.find_all("a", href=True):
        text = a.text.strip().replace(" ", "").replace("\n", "")
        if ("港交所公告" in text or "业绩公告" in text) and ".pdf" in a["href"].lower():
            target_url = a["href"]
            if not target_url.startswith("http"):
                target_url = "https://www.tencent.com" + target_url
            break
            
    if target_url:
        print(f"[fetch_pdf] 找到最新财报 PDF: {target_url}")
    else:
        print("[fetch_pdf] 未能在页面中找到匹配的 PDF 链接")
        
    return target_url

def fetch_all():
    url = get_latest_tencent_pdf_url()
    if not url:
        return None
    return extract_financials_from_pdf(url)

if __name__ == "__main__":
    data = fetch_all()
    import json
    print(json.dumps(data, ensure_ascii=False, indent=2))
