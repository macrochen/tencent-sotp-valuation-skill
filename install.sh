#!/bin/bash
# Tencent SOTP Valuation Skill - Installation Script

set -e

echo "🚀 Installing Tencent SOTP Valuation Skill..."

SKILL_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SKILL_DIR"

# Check Python version
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 could not be found."
    exit 1
fi

# Create virtual environment if it doesn't exist
if [ ! -d ".venv" ]; then
    echo "📦 创建虚拟环境..."
    python3 -m venv .venv
fi

echo "📥 安装依赖..."
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt

echo "✅ 安装完成！"
echo ""
echo "👉 运行估值："
echo "   ~/.agents/skills/tencent-sotp-valuation-skill/.venv/bin/python ~/.agents/skills/tencent-sotp-valuation-skill/scripts/run.py"
echo ""
echo "可选参数："
echo "   --pe 25          覆盖中性合理PE"
echo "   --discount 0.8   覆盖流动性折扣"
echo "   --fx 0.91        覆盖港币人民币汇率"
echo "   --baseline-only  强制使用回退基线数据"
echo "   --output <path>  指定输出路径"
