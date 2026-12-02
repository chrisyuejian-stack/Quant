#!/usr/bin/env bash
set -euo pipefail

echo "=== 1. Python 与依赖 ==="
python3 --version
python3 -c "import numpy, pandas; print('numpy', numpy.__version__, 'pandas', pandas.__version__)"

echo "=== 2. 宏观信号复算校验 ==="
python3 tools/validate_macro_signals.py

echo "=== 3. 确认延迟重放校验 ==="
python3 track1_live/analysis/gpt_replay_2026-12-01.py | head -n 10

echo "=== 4. 本地回测引擎冒烟测试 ==="
python3 -m engine.backtester \
  --strategy track1_live/strategy/adaptive_satellite_v2.19.py \
  --start 2023-01-03 --end 2023-03-31 --cash 100000 \
  --data-dir "${JQ_DATA_DIR:-data/jq}" \
  --out /tmp/jqsim_check_smoke >/dev/null
python3 -c "
import json
s = json.load(open('/tmp/jqsim_check_smoke/summary.json'))
print('可用 | smoke 2023Q1:', s['total_return_pct'], '% | 耗时:', s['elapsed_seconds'], 's')
"
