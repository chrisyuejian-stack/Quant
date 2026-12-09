#!/usr/bin/env bash
# ==============================================================================
# Mac mini / 本机一键打通 Cursor CLI (cursor-agent) 直调 Grok 省流量红队盲审桥
#
# 设计目标：
#   1. 解决“云端 AI 无法直接操控本机 Cursor”的物理隔离问题；
#   2. 极致省流量/省额度：仅投喂压缩档案 docs/strategy_audit/grok_compact_dossier.md
#      （约 868 行，较通读 7,000 行全仓 + 多轮 Agent tool-call 节省 ~90% 额度）；
#   3. 自动拉齐 origin/main、调用 cursor-agent --print 单轮输出并写入
#      docs/strategy_audit/review_grok_champions.md，自动提交推送并提 PR。
#
# 用法：
#   bash tools/run_grok_audit_mac.sh
#   GROK_MODEL="grok-4" bash tools/run_grok_audit_mac.sh   # 可选：手动指定模型名
# ==============================================================================
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"

echo "=== 1. 检查 Cursor CLI (cursor-agent) ==="
CLI_BIN=""
if command -v cursor-agent >/dev/null 2>&1; then
  CLI_BIN="$(command -v cursor-agent)"
elif [ -x "$HOME/.local/bin/cursor-agent" ]; then
  CLI_BIN="$HOME/.local/bin/cursor-agent"
else
  echo "未检测到 cursor-agent，正在安装官方 Cursor CLI..."
  curl https://cursor.com/install -fsS | bash
  export PATH="$HOME/.local/bin:$PATH"
  CLI_BIN="$(command -v cursor-agent || echo "$HOME/.local/bin/cursor-agent")"
fi

if [ ! -x "$CLI_BIN" ]; then
  echo "❌ 安装 cursor-agent 失败，请手动执行：curl https://cursor.com/install -fsS | bash"
  exit 1
fi
echo "✅ 使用 CLI: $CLI_BIN ($("$CLI_BIN" --version 2>/dev/null || echo 'ok'))"

echo "=== 2. 检查 Cursor 登录态 ==="
if [ -z "${CURSOR_API_KEY:-}" ]; then
  if ! "$CLI_BIN" status >/dev/null 2>&1; then
    echo "⚠️ 当前未登录 Cursor CLI，即将拉起登录（一次性授权，之后免登录）..."
    "$CLI_BIN" login
  fi
fi
echo "✅ Cursor 认证就绪"

echo "=== 3. 探测可用 Grok 模型（严禁开启 Max Mode 省额度） ==="
MODEL="${GROK_MODEL:-}"
if [ -z "$MODEL" ]; then
  MODELS_OUT="$("$CLI_BIN" models 2>/dev/null || true)"
  # 优先挑标准/非 max 的 grok 模型 ID
  MODEL="$(printf '%s\n' "$MODELS_OUT" | grep -i 'grok' | grep -vi 'max' | head -n 1 | awk '{print $1}' | sed 's/[^A-Za-z0-9._:-]//g' || true)"
  if [ -z "$MODEL" ]; then
    MODEL="$(printf '%s\n' "$MODELS_OUT" | grep -i 'grok' | head -n 1 | awk '{print $1}' | sed 's/[^A-Za-z0-9._:-]//g' || true)"
  fi
fi
if [ -z "$MODEL" ]; then
  echo "❌ 未从 cursor-agent models 自动识别到 Grok 模型。请先运行："
  echo "   $CLI_BIN models | grep -i grok"
  echo "然后用 GROK_MODEL=\"<模型名>\" bash tools/run_grok_audit_mac.sh 重新运行。"
  exit 1
fi
echo "✅ 选用省流量模型: $MODEL"

echo "=== 4. 同步最新 main 并切出独立审计分支 ==="
git fetch origin '+refs/heads/*:refs/remotes/origin/*'
BRANCH="grok/champion-blind-audit"
if git show-ref --verify --quiet "refs/remotes/origin/$BRANCH"; then
  BRANCH="grok/champion-blind-audit-$(date +%Y%m%d-%H%M%S)"
fi
git checkout -b "$BRANCH" origin/main

DOSSIER="docs/strategy_audit/grok_compact_dossier.md"
OUT_FILE="docs/strategy_audit/review_grok_champions.md"
if [ ! -f "$DOSSIER" ]; then
  echo "❌ 缺少压缩档案: $DOSSIER"
  exit 1
fi

echo "=== 5. 单轮低流量直调 Grok（禁多轮工具循环） ==="
PROMPT_HEADER=$(cat <<'EOF'
你是独立红队量化审计专家（Grok）。请严格遵守省额度铁律：
- 严禁调用任何文件读取/搜索/终端工具，严禁扫描仓库，不要输出寒暄过程；
- 仅基于下方提供的《省流量红队盲审压缩档案》（已含精确行号与真值），在 1 轮内直接输出完整的 Markdown 审计报告。

重点死磕三大维度：
1. 未来函数与信息泄露：逐行审视 get_price / get_extras / attribute_history、跨时区 QDII T-2 溢价、crowding_monitor.py 成交额分位与吸收率 AR 窗口、以及静态 ETF 池的事后挑选/幸存者偏差（重点怀疑 w16_d9 的 -2.87% MaxDD / Calmar 2.707）。
2. 代码逻辑缺陷与实盘陷阱：权重边界、奇异协方差、跨腿合并冲突、TriLeg V1.1 100股整手预检（百元债 ETF 截断）、冷启动 on_daily_first_init、T+0/T+1 交收。
3. 策略真实有效性：358 项实验多重检验下的过拟合风险（重点对比 w11_e4 24参 vs w14_e8 43参 vs w16_e10 49参）、2017-2025 债牛+黄金牛+美股牛顺风依赖（债熊/黄金跌 -20%/电风扇震荡下谁最先崩）。

输出结构要求：
- 一、执行摘要与总体红/黄/绿灯评级（对 6 个模型逐一评级 + 最敢拿真钱跑的 Top 2）
- 二、问题清单（严格按 [P0/P1/P2-编号] 分级，每条标明精确文件路径与行号 + 机理证据 + 最小修复方案）
- 三、冷酷裁决：现役 TriLeg V1.1 模拟盘能否继续跑？w14_e8 / w16_d9 哪些机制该留、哪些复杂度必须砍？

================ 以下为压缩档案正文 ================
EOF
)

FULL_PROMPT="${PROMPT_HEADER}"$'\n\n'"$(cat "$DOSSIER")"
TMP_OUT="$(mktemp)"
trap 'rm -f "$TMP_OUT"' EXIT

"$CLI_BIN" --print --model "$MODEL" "$FULL_PROMPT" > "$TMP_OUT"

if [ ! -s "$TMP_OUT" ] || [ "$(wc -c < "$TMP_OUT")" -lt 400 ]; then
  echo "❌ Grok 输出异常为空或过短，内容如下："
  cat "$TMP_OUT"
  exit 1
fi

{
  echo "<!-- Generated via tools/run_grok_audit_mac.sh | model=${MODEL} | date=$(date -u +%Y-%m-%dT%H:%M:%SZ) -->"
  echo ""
  cat "$TMP_OUT"
} > "$OUT_FILE"

echo "✅ 已生成盲审报告: $OUT_FILE ($(wc -l < "$OUT_FILE") 行, $(wc -c < "$OUT_FILE") 字节)"

echo "=== 6. 提交推送并创建 PR ==="
git add "$OUT_FILE"
git -c user.name="Grok" commit -m "[docs] Grok 优势模型单轮省流量红队盲审报告"
git push -u origin "$BRANCH"

if command -v gh >/dev/null 2>&1; then
  gh pr create \
    --base main \
    --head "$BRANCH" \
    --title "[docs] Grok 优势模型红队盲审报告（逻辑/未来函数/有效性）" \
    --body "通过 \`tools/run_grok_audit_mac.sh\` 单轮低流量直调 Cursor Grok (\`${MODEL}\`) 生成的独立红队盲审报告：\`docs/strategy_audit/review_grok_champions.md\`。" \
    || echo "ℹ️ PR 可能已存在，已更新分支 $BRANCH。"
else
  echo "ℹ️ 未检测到 gh CLI，已推送分支 $BRANCH，请到 GitHub 打开 PR。"
fi

echo "🎉 全部完成！现在可以回到 Gemini 让我逐条交叉复核 Grok 报告。"
