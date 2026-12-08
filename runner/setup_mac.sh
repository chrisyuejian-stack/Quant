#!/usr/bin/env bash
set -euo pipefail

# Mac mini 一键部署脚本：不依赖任何 AI，本地自主跑回测并自动推 GitHub
# 默认工作目录: ~/jqsim
# 默认原始数据来源: ~/Documents/jq_upload

JQSIME_HOME="${JQSIME_HOME:-$HOME/jqsim}"
REPO_DIR="$JQSIME_HOME/Quant"
DATA_DIR="$JQSIME_HOME/data"
SRC_UPLOAD="${SRC_UPLOAD:-$HOME/Documents/jq_upload}"
VENV_DIR="$JQSIME_HOME/.venv"
LOG_DIR="$JQSIME_HOME/logs"
PLIST_PATH="$HOME/Library/LaunchAgents/com.quant.jqsim-runner.plist"
WATCH_BRANCH="${RUNNER_WATCH_BRANCH:-main}"
RESULTS_BRANCH="${RUNNER_RESULTS_BRANCH:-runner-results}"

echo "=== 1. 检查 Python3 环境 ==="
PY_BIN=""
for cand in /opt/homebrew/bin/python3 /usr/local/bin/python3 "$(command -v python3 || true)"; do
  if [ -n "$cand" ] && [ -x "$cand" ]; then
    # 避免 macOS 未装 Xcode CLT 时的空壳 /usr/bin/python3 弹窗阻塞
    if "$cand" --version >/dev/null 2>&1; then
      PY_BIN="$cand"
      break
    fi
  fi
done

if [ -z "$PY_BIN" ]; then
  if command -v brew >/dev/null 2>&1; then
    echo "未检测到可用 Python3，尝试通过 Homebrew 安装 python@3.12..."
    brew install python@3.12
    PY_BIN="$(brew --prefix python@3.12)/bin/python3.12"
  else
    echo "❌ 未检测到可用 Python3（且未安装 Homebrew）。"
    echo "请先在终端安装 Homebrew 或官方 Python 3.12："
    echo "  方法A（推荐）: /bin/bash -c \"\$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)\" && brew install python@3.12"
    echo "  方法B: 访问 https://www.python.org/downloads/macos/ 下载安装包"
    exit 1
  fi
fi
echo "使用 Python: $PY_BIN ($("$PY_BIN" --version))"

echo "=== 2. 创建目录与虚拟环境 ($VENV_DIR) ==="
mkdir -p "$JQSIME_HOME" "$DATA_DIR" "$LOG_DIR"
if [ ! -d "$VENV_DIR" ]; then
  "$PY_BIN" -m venv "$VENV_DIR"
fi
"$VENV_DIR/bin/python" -m pip install --upgrade pip -q
"$VENV_DIR/bin/python" -m pip install -q numpy pandas
"$VENV_DIR/bin/python" -m pip install -q pyarrow duckdb akshare || echo "⚠️ 可选数据湖依赖 (pyarrow/duckdb/akshare) 安装跳过，将使用内置 CSV/SQLite 兼容层"

echo "=== 3. 准备仓库 ($REPO_DIR) ==="
if [ ! -d "$REPO_DIR/.git" ]; then
  git clone https://github.com/chrisyuejian-stack/Quant.git "$REPO_DIR"
fi
cd "$REPO_DIR"
git fetch origin
git checkout "$WATCH_BRANCH"
git pull --ff-only origin "$WATCH_BRANCH"

echo "=== 4. 整理数据 ($SRC_UPLOAD -> $DATA_DIR) ==="
"$VENV_DIR/bin/python" "$REPO_DIR/runner/prepare_data.py" \
  --src "$SRC_UPLOAD" \
  --dst "$DATA_DIR" \
  --repo-data "$REPO_DIR/data/jq" \
  --build-parquet

echo "=== 5. 检查 Git 推送权限 ==="
git config user.name "MacRunner"
if ! git config user.email >/dev/null 2>&1; then
  git config user.email "macrunner@users.noreply.github.com"
fi
if command -v gh >/dev/null 2>&1 && gh auth status >/dev/null 2>&1; then
  gh auth setup-git >/dev/null 2>&1 || true
fi
git ls-remote origin >/dev/null 2>&1 || {
  echo "⚠️ 请先确认本机已配置 GitHub push 凭据（gh auth login 或 SSH/HTTPS token）。"
  exit 1
}

echo "=== 6. 检查 Cloudflare 实时上报配置 ($JQSIME_HOME/secrets.env) ==="
SECRETS_EXAMPLE="$JQSIME_HOME/secrets.env.example"
cat > "$SECRETS_EXAMPLE" <<'SECEOF'
CF_API_BASE=https://quant.chrisyuejian.app
RUNNER_TOKEN=REPLACE_WITH_YOUR_64_HEX_RUNNER_TOKEN
SECEOF
chmod 600 "$SECRETS_EXAMPLE"
if [ -f "$JQSIME_HOME/secrets.env" ]; then
  chmod 600 "$JQSIME_HOME/secrets.env"
  echo "✅ 已检测到 $JQSIME_HOME/secrets.env，测试 Cloudflare 心跳连通性..."
  "$VENV_DIR/bin/python" -c "
import sys; sys.path.insert(0, '$REPO_DIR')
from runner.cf_client import CFClient
cf = CFClient(secrets_path='$JQSIME_HOME/secrets.env')
if cf.enabled:
    cf.heartbeat(status='idle')
    print('✅ Cloudflare 线上控制台心跳连通成功:', cf.api_base, 'runner_id=', cf.runner_id)
else:
    print('⚠️ secrets.env 未填完整 CF_API_BASE 或 RUNNER_TOKEN')
" || echo "⚠️ Cloudflare 心跳暂未连通（请检查 Access Bypass /api/runner/* 或 RUNNER_TOKEN，本地回测不受影响）"
else
  echo "⚠️ 未检测到 $JQSIME_HOME/secrets.env（已生成示例 $SECRETS_EXAMPLE），当前将仅走 GitHub 模式。"
fi

echo "=== 7. 安装 launchd 常驻任务 ($PLIST_PATH + 每日 16:45 数据对账追更) ==="
mkdir -p "$HOME/Library/LaunchAgents"
cat > "$PLIST_PATH" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>com.quant.jqsim-runner</string>
  <key>ProgramArguments</key>
  <array>
    <string>$VENV_DIR/bin/python</string>
    <string>$REPO_DIR/runner/mac_runner.py</string>
    <string>--once</string>
    <string>--watch-branch</string>
    <string>$WATCH_BRANCH</string>
    <string>--results-branch</string>
    <string>$RESULTS_BRANCH</string>
    <string>--data-dir</string>
    <string>$DATA_DIR</string>
  </array>
  <key>WorkingDirectory</key>
  <string>$REPO_DIR</string>
  <key>EnvironmentVariables</key>
  <dict>
    <key>JQ_DATA_DIR</key>
    <string>$DATA_DIR</string>
    <key>JQ_SECRETS_FILE</key>
    <string>$JQSIME_HOME/secrets.env</string>
    <key>PYTHONUNBUFFERED</key>
    <string>1</string>
    <key>PATH</key>
    <string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin</string>
  </dict>
  <key>StartInterval</key>
  <integer>30</integer>
  <key>RunAtLoad</key>
  <true/>
  <key>StandardOutPath</key>
  <string>$LOG_DIR/runner.log</string>
  <key>StandardErrorPath</key>
  <string>$LOG_DIR/runner.err.log</string>
</dict>
</plist>
EOF

SYNC_PLIST="$HOME/Library/LaunchAgents/com.quant.jqsim-daily-sync.plist"
cat > "$SYNC_PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>com.quant.jqsim-daily-sync</string>
  <key>ProgramArguments</key>
  <array>
    <string>$VENV_DIR/bin/python</string>
    <string>$REPO_DIR/tools/data_sync/sync_daily.py</string>
    <string>--data-dir</string>
    <string>$DATA_DIR</string>
  </array>
  <key>WorkingDirectory</key>
  <string>$REPO_DIR</string>
  <key>StartCalendarInterval</key>
  <dict>
    <key>Hour</key>
    <integer>16</integer>
    <key>Minute</key>
    <integer>45</integer>
  </dict>
  <key>StandardOutPath</key>
  <string>$LOG_DIR/daily_sync.log</string>
  <key>StandardErrorPath</key>
  <string>$LOG_DIR/daily_sync.err.log</string>
</dict>
</plist>
EOF

launchctl unload "$PLIST_PATH" >/dev/null 2>&1 || true
launchctl load "$PLIST_PATH"
launchctl unload "$SYNC_PLIST" >/dev/null 2>&1 || true
launchctl load "$SYNC_PLIST"
echo "✅ launchd 常驻服务与每日 16:45 四门对账增量同步器已启动。"

echo "=== 8. 立即执行首轮扫描 ==="
"$VENV_DIR/bin/python" "$REPO_DIR/runner/mac_runner.py" \
  --once \
  --watch-branch "$WATCH_BRANCH" \
  --results-branch "$RESULTS_BRANCH" \
  --data-dir "$DATA_DIR"

echo "🎉 部署完成！实时日志命令: tail -f $LOG_DIR/runner.log $LOG_DIR/daily_sync.log"
