#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
S5/S7 独立研究 派发生成器：为每一波生成深度消融+压测任务 spec，交给 Mac mini 自动执行。

用法：
  python3 tools/s5s7_dispatch.py --wave w01 [--date 2026-12-10] [--end 2025-12-31] [--dry-run]

每波生成一个「基线 + 单变量消融 + 2D 参数高原 + 成本/资金/起点压测」的深度矩阵，
命名 `YYYY-MM-DD_s5s7_{wave}_{idx}_{slug}`，全部 end_date <= 2025-12-31（信息防火墙）。
"""
import argparse
import datetime
import json
import os

STRATEGY = "track2_research/ideas/008_s5s7_smallcap_alpha/s5s7_smallcap_alpha_v1.py"
JOBS_DIR = os.path.join(os.path.dirname(__file__), "..", "jobs")

BASE = {
    "universe_mode": "csi500_1000",
    "min_avg_money_20": 3000.0,
    "exclude_st": True,
    "w_reversal": 0.50,
    "w_turnover": 0.50,
    "reversal_lookback": 20,
    "top_k": 20,
    "weight_mode": "equal",
    "max_single_weight": 0.10,
    "shield_mode": "ma120_cash",
    "mkt_ma_window": 120,
    "cost_stress_mult": 1.0,
}


def _ov(**kw):
    d = dict(BASE)
    d.update(kw)
    return d


def build_matrix():
    """返回 [(slug, params_override, start_date, initial_cash)] 深度矩阵。"""
    M = []
    SD, ED = "2017-01-03", "2025-12-31"

    # 1. 基线
    M.append(("baseline", _ov(), SD, 250000.0))

    # 2. 单变量消融：因子权重
    M.append(("pure_s5_reversal", _ov(w_reversal=1.0, w_turnover=0.0), SD, 250000.0))
    M.append(("pure_s7_turnover", _ov(w_reversal=0.0, w_turnover=1.0), SD, 250000.0))
    M.append(("w_rev_0p3", _ov(w_reversal=0.3, w_turnover=0.7), SD, 250000.0))
    M.append(("w_rev_0p7", _ov(w_reversal=0.7, w_turnover=0.3), SD, 250000.0))

    # 3. 单变量消融：反转回看窗口
    for lb in (10, 40, 60):
        M.append((f"rev_lb_{lb}", _ov(reversal_lookback=lb), SD, 250000.0))

    # 4. 单变量消融：持仓数量
    for tk in (10, 30):
        M.append((f"topk_{tk}", _ov(top_k=tk), SD, 250000.0))

    # 5. 单变量消融：宇宙
    M.append(("uni_csi500", _ov(universe_mode="csi500"), SD, 250000.0))
    M.append(("uni_csi1000", _ov(universe_mode="csi1000"), SD, 250000.0))

    # 6. 单变量消融：盾牌
    M.append(("shield_none", _ov(shield_mode="none"), SD, 250000.0))
    M.append(("shield_shortbond", _ov(shield_mode="ma120_shortbond"), SD, 250000.0))

    # 7. 单变量消融：流动性过滤
    M.append(("minmoney_5000", _ov(min_avg_money_20=5000.0), SD, 250000.0))

    # 8. 2D 参数高原：w_rev × w_turn
    for wr in (0.3, 0.5, 0.7):
        for wt in (0.3, 0.5, 0.7):
            if wr == 0.5 and wt == 0.5:
                continue  # 即 baseline
            M.append((f"plat_rev{int(wr*10)}_turn{int(wt*10)}", _ov(w_reversal=wr, w_turnover=wt), SD, 250000.0))

    # 9. 成本压力
    for mult in (2.0, 3.0):
        M.append((f"cost{int(mult)}x", _ov(cost_stress_mult=mult), SD, 250000.0))

    # 10. 资金尺度
    M.append(("cash100k", _ov(), SD, 100000.0))
    M.append(("cash1m", _ov(), SD, 1000000.0))

    # 11. 起点压力（冷启动）
    M.append(("start2018", _ov(), "2018-01-02", 250000.0))
    M.append(("start2022", _ov(), "2022-01-04", 250000.0))
    M.append(("start2016", _ov(), "2016-01-04", 250000.0))

    return M, ED


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wave", required=True, help="如 w01")
    ap.add_argument("--date", default=datetime.date.today().isoformat())
    ap.add_argument("--end", default="2025-12-31")
    ap.add_argument("--author", default="DeepSeek")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    matrix, end_default = build_matrix()
    end = args.end if args.end != "2025-12-31" else end_default
    created = []
    for idx, (slug, params, sd, cash) in enumerate(matrix, start=1):
        jid = f"{args.date}_s5s7_{args.wave}_{idx:02d}_{slug}"
        d = os.path.join(JOBS_DIR, jid)
        spec = {
            "job_id": jid,
            "author": args.author,
            "strategy": STRATEGY,
            "start_date": sd,
            "end_date": end,
            "initial_cash": cash,
            "benchmark": "000852.XSHG",
            "price_mode": "open",
            "params_override": params,
            "reconcile_against": None,
            "notes": f"[S5S7 {args.wave}] {slug}",
        }
        if args.dry_run:
            print("dry-run:", jid, sd, cash, {k: v for k, v in params.items() if v != BASE.get(k)})
            continue
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "spec.json"), "w", encoding="utf-8") as f:
            json.dump(spec, f, ensure_ascii=False, indent=2)
            f.write("\n")
        created.append(jid)

    if not args.dry_run:
        print(f"已生成 {len(created)} 个 S5/S7 {args.wave} 任务（end_date={end}）")


if __name__ == "__main__":
    main()
