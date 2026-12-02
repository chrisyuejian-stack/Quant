# -*- coding: utf-8 -*-
"""
将 ~/Documents/jq_upload（以及仓库 data/jq/ 里的补充小表）整理合并到 ~/jqsim/data，
校验 SHA256SUMS.txt，并预构建本地回测引擎缓存。

用法:
  python3 runner/prepare_data.py --src "$HOME/Documents/jq_upload" --dst "$HOME/jqsim/data"
"""
import argparse
import glob
import hashlib
import os
import re
import shutil
import sys


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def load_sha256sums(paths):
    sums = {}
    for p in paths:
        if p and os.path.isfile(p):
            with open(p, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    parts = line.split()
                    if len(parts) >= 2:
                        sums[parts[1]] = parts[0]
    return sums


def merge_parts(src_dirs, dst_dir, expected_sums):
    # 找到所有 *.part_aa（支持 *.csv.gz.part_aa 或 *.part000）
    groups = {}
    for d in src_dirs:
        if not d or not os.path.isdir(d):
            continue
        for p in sorted(glob.glob(os.path.join(d, '*.part_*'))):
            base = re.sub(r'\.part_[a-zA-Z0-9]+$', '', os.path.basename(p))
            groups.setdefault(base, []).append(p)

    for base, parts in sorted(groups.items()):
        # 若有多个目录提供同名分卷，只取来自同一个目录的一组
        first_dir = os.path.dirname(parts[0])
        parts = sorted([p for p in parts if os.path.dirname(p) == first_dir])
        out_path = os.path.join(dst_dir, base)
        if os.path.isfile(out_path) and base in expected_sums:
            if sha256_file(out_path) == expected_sums[base]:
                print(f'[OK] {base} 已存在且校验通过')
                continue
        print(f'[MERGE] {base} <- {len(parts)} 个分卷')
        with open(out_path, 'wb') as w:
            for p in parts:
                with open(p, 'rb') as r:
                    shutil.copyfileobj(r, w, length=1024 * 1024)
        if base in expected_sums:
            got = sha256_file(out_path)
            exp = expected_sums[base]
            if got != exp:
                raise RuntimeError(f'SHA256 mismatch for {base}: got {got}, expected {exp}')
            print(f'[OK] {base} SHA256 校验通过')


def copy_single_files(src_dirs, dst_dir):
    # 按优先级从 src_dirs 复制非分卷 csv/csv.gz
    copied = set()
    for d in src_dirs:
        if not d or not os.path.isdir(d):
            continue
        for p in sorted(glob.glob(os.path.join(d, '*.csv')) + glob.glob(os.path.join(d, '*.csv.gz'))):
            name = os.path.basename(p)
            if '.part_' in name:
                continue
            # 如果已有同名 .csv.gz 已合并好，跳过未压缩版（例如 fund_2022.csv）
            if name.endswith('.csv') and os.path.isfile(os.path.join(dst_dir, name + '.gz')):
                continue
            dst_p = os.path.join(dst_dir, name)
            if name in copied:
                continue
            if os.path.isfile(dst_p) and os.path.getsize(dst_p) == os.path.getsize(p):
                copied.add(name)
                continue
            print(f'[COPY] {name} <- {d}')
            shutil.copy2(p, dst_p)
            copied.add(name)


def main():
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', default=os.path.expanduser('~/Documents/jq_upload'))
    ap.add_argument('--dst', default=os.path.expanduser('~/jqsim/data'))
    ap.add_argument('--repo-data', default=os.path.join(repo_root, 'data', 'jq'))
    ap.add_argument('--no-cache', action='store_true')
    args = ap.parse_args()

    os.makedirs(args.dst, exist_ok=True)
    sums = load_sha256sums([
        os.path.join(args.src, 'SHA256SUMS.txt'),
        os.path.join(args.repo_data, 'SHA256SUMS.txt'),
    ])

    # 优先使用用户目录，缺失小表由仓库 data/jq 补齐
    src_dirs = [args.src, args.repo_data]
    merge_parts(src_dirs, args.dst, sums)
    copy_single_files(src_dirs, args.dst)

    # 校验关键文件是否齐备
    required = ['trade_days.csv', 'securities.csv', 'px_index_etf.csv', 'is_st.csv',
                'shibor_1w.csv', 'margin_total.csv', 'conbond_daily_median.csv']
    missing = [r for r in required if not (os.path.isfile(os.path.join(args.dst, r)) or os.path.isfile(os.path.join(args.dst, r + '.gz')))]
    if missing:
        print(f'[WARN] 缺少基础文件: {missing}')

    if not args.no_cache:
        sys.path.insert(0, repo_root)
        from engine.data_store import DataStore
        print('[CACHE] 正在构建本地回测二进制面板缓存...')
        ds = DataStore(data_dir=args.dst)
        print(f'[READY] 交易日={len(ds.trade_days)}, 行情({len(ds.px_days)}天 x {len(ds.px_codes)}标的), 估值({len(ds.fund_days)}天 x {len(ds.fund_codes)}股)')


if __name__ == '__main__':
    main()
