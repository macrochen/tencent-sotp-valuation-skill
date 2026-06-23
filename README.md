# tencent-sotp-valuation-skill

用巴菲特给伯克希尔估值的方式为腾讯控股（HK 0700）进行分部估值的 Skill。

## 方法论

核心公式：

```
腾讯合理价值 = 经营盈利 × (1 - 所得税率) × 合理PE + 投资组合价值
```

- **经营盈利**：采用腾讯 2023Q4 财报调整后的新版口径，剔除利息收入、投资收益/亏损净额、联合营分占盈利，保留股份酬金、无形资产摊销、减值拨备等非现金支出。
- **投资组合价值**：上市投资公允价值 × 0.8 流动性折扣 + 非上市投资账面价值。
- **合理PE**：默认 25 倍（中性），保守 20 倍，乐观 30 倍。

详细方法论见 `references/valuation-methodology.md`。

## 安装

```bash
bash ~/.agents/skills/tencent-sotp-valuation-skill/install.sh
```

这会创建 `.venv` 并安装依赖（httpx, akshare, pandas）。

## 使用

```bash
# 默认运行（自动抓取数据 + 估值）
~/.agents/skills/tencent-sotp-valuation-skill/.venv/bin/python ~/.agents/skills/tencent-sotp-valuation-skill/scripts/run.py

# 自定义参数
~/.agents/skills/tencent-sotp-valuation-skill/.venv/bin/python ~/.agents/skills/tencent-sotp-valuation-skill/scripts/run.py --pe 28 --discount 0.75

# 强制使用回退基线（跳过自动抓取财报）
~/.agents/skills/tencent-sotp-valuation-skill/.venv/bin/python ~/.agents/skills/tencent-sotp-valuation-skill/scripts/run.py --baseline-only

# 指定输出路径
~/.agents/skills/tencent-sotp-valuation-skill/.venv/bin/python ~/.agents/skills/tencent-sotp-valuation-skill/scripts/run.py --output ~/my-report/
```

## 输出

报告默认输出到 `~/outputs/tencent-sotp-valuation-skill/<yyyy-mm-dd-腾讯估值>/`：
- `00-估值报告.md`：完整估值报告
- `01-原始数据.json`：抓取的原始数据和计算中间结果

## 数据来源

| 数据类型 | 来源 | 可靠性 |
|---------|------|--------|
| 实时股价/市值/股本/PE | 东方财富 push2 API | 高（实时） |
| 港币人民币汇率 | 东方财富外汇接口 | 高（实时） |
| 经营盈利/所得税 | akshare 港股财务接口 | 中（可能有字段名差异） |
| 上市/非上市投资 | akshare 港股财务接口 | 中（可能不完整） |
| 回退基线 | references/tencent-financials-baseline.md | 低（需定期更新） |

## 参数说明

| 参数 | 默认值 | CLI 选项 | 说明 |
|------|--------|---------|------|
| 中性PE | 25 | `--pe` | 基于腾讯盈利能力和护城河 |
| 保守PE | 20 | 自动（PE-5） | 谨慎情景 |
| 乐观PE | 30 | 自动（PE+5） | 乐观情景 |
| 流动性折扣 | 0.8 | `--discount` | 上市投资打8折 |
| 汇率 | 实时抓取 | `--fx` | 港币人民币汇率 |

## 目录结构

```
tencent-sotp-valuation-skill/
├── SKILL.md                      # Skill 定义（触发词、方法论、流程）
├── README.md                     # 本文件
├── install.sh                    # 安装脚本
├── requirements.txt              # Python 依赖
├── .gitignore
├── scripts/
│   ├── run.py                    # 主入口（venv 自举 + 编排）
│   ├── fetch_market_data.py      # 东方财富实时行情
│   ├── fetch_financials.py       # akshare 财报数据
│   ├── calculate_valuation.py    # 估值公式计算
│   └── generate_report.py        # Markdown 报告生成
├── references/
│   ├── valuation-methodology.md  # 估值方法论详解
│   ├── tencent-financials-baseline.md # 回退基线数据
│   └── tencent-report-structure.md    # 腾讯财报科目映射
└── assets/
    └── report-template.md        # 报告模板
```

## 维护

- **更新基线数据**：每季度财报发布后，更新 `references/tencent-financials-baseline.md` 中的关键数据
- **检查 akshare 接口**：akshare 更新后字段名可能变化，若自动抓取失败，检查 `fetch_financials.py` 中的字段映射
- **调整PE**：根据市场利率环境和行业前景，可通过 `--pe` 参数调整

## 来源

- 方法论：《用巴菲特的方式给腾讯估值-进阶篇》
- 巴菲特 1995 年致股东信（伯克希尔估值方式）
