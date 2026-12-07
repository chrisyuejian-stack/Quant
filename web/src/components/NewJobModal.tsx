import { useEffect, useState } from 'react';
import { Play, X } from 'lucide-react';
import type { JobRecord, JobSpec, StrategiesResponse } from '../types';

interface NewJobModalProps {
  open: boolean;
  onClose: () => void;
  strategiesData: StrategiesResponse;
  cloneSource: JobRecord | null;
  onSubmit: (spec: Omit<JobSpec, 'job_id'> & { job_id?: string }) => Promise<void>;
}

export function NewJobModal({ open, onClose, strategiesData, cloneSource, onSubmit }: NewJobModalProps) {
  const [strategy, setStrategy] = useState('track1_live/strategy/adaptive_satellite_v2.19.py');
  const [startDate, setStartDate] = useState('2023-01-03');
  const [endDate, setEndDate] = useState('2026-08-14');
  const [initialCash, setInitialCash] = useState(100000);
  const [benchmark, setBenchmark] = useState('000852.XSHG');
  const [priceMode, setPriceMode] = useState<'open' | 'mid'>('open');
  const [reconcileOn, setReconcileOn] = useState(true);
  const [reconcileRef, setReconcileRef] = useState('track1_live/backtests/v2.19');
  const [notes, setNotes] = useState('');
  const [jobIdCustom, setJobIdCustom] = useState('');
  const [paramsText, setParamsText] = useState('{}');
  const [err, setErr] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  // Quick parameter helper fields
  const [rebalanceDays, setRebalanceDays] = useState('');
  const [growthMinScore, setGrowthMinScore] = useState('');
  const [conbondFixedWeight, setConbondFixedWeight] = useState('');

  useEffect(() => {
    if (!open) return;
    setErr(null);
    if (cloneSource) {
      setStrategy(cloneSource.strategy);
      setStartDate(cloneSource.start_date);
      setEndDate(cloneSource.end_date);
      setInitialCash(cloneSource.initial_cash || 100000);
      setBenchmark(cloneSource.benchmark || '000852.XSHG');
      setPriceMode(cloneSource.price_mode || 'open');
      setReconcileOn(Boolean(cloneSource.reconcile_against));
      setReconcileRef(cloneSource.reconcile_against || 'track1_live/backtests/v2.19');
      setNotes(`对照 ${cloneSource.job_id}: `);
      setJobIdCustom('');
      setParamsText(JSON.stringify(cloneSource.params_override || {}, null, 2));
    } else {
      setJobIdCustom('');
      setNotes('');
      setParamsText('{}');
    }
    setRebalanceDays('');
    setGrowthMinScore('');
    setConbondFixedWeight('');
  }, [open, cloneSource]);

  if (!open) return null;

  function applyPreset(presetSpec: Partial<JobSpec>, name: string) {
    if (presetSpec.strategy) setStrategy(presetSpec.strategy);
    if (presetSpec.start_date) setStartDate(presetSpec.start_date);
    if (presetSpec.end_date) setEndDate(presetSpec.end_date);
    if (presetSpec.initial_cash) setInitialCash(presetSpec.initial_cash);
    if (presetSpec.benchmark) setBenchmark(presetSpec.benchmark);
    if (presetSpec.price_mode) setPriceMode(presetSpec.price_mode);
    setReconcileOn(Boolean(presetSpec.reconcile_against));
    if (presetSpec.reconcile_against) setReconcileRef(presetSpec.reconcile_against);
    setParamsText(JSON.stringify(presetSpec.params_override || {}, null, 2));
    setNotes(name);
  }

  function mergeQuickParam(key: string, rawVal: string) {
    try {
      const cur = JSON.parse(paramsText || '{}') as Record<string, unknown>;
      if (rawVal.trim() === '') {
        delete cur[key];
      } else {
        const num = Number(rawVal);
        cur[key] = Number.isNaN(num) ? rawVal : num;
      }
      setParamsText(JSON.stringify(cur, null, 2));
      setErr(null);
    } catch {
      setErr('下方参数 JSON 格式不合法，请先修正后再使用快捷表单');
    }
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setErr(null);
    let parsedParams: Record<string, unknown> = {};
    try {
      const obj = JSON.parse(paramsText || '{}');
      if (typeof obj !== 'object' || obj === null || Array.isArray(obj)) {
        throw new Error('params_override 必须是 JSON 对象');
      }
      parsedParams = obj;
    } catch (ex) {
      setErr(`参数 JSON 解析失败: ${(ex as Error).message}`);
      return;
    }
    if (startDate >= endDate) {
      setErr('开始日期必须早于结束日期');
      return;
    }

    setSubmitting(true);
    try {
      await onSubmit({
        job_id: jobIdCustom.trim() || undefined,
        author: 'User',
        strategy,
        start_date: startDate,
        end_date: endDate,
        initial_cash: Number(initialCash) || 100000,
        benchmark: benchmark.trim() || '000852.XSHG',
        price_mode: priceMode,
        params_override: parsedParams,
        reconcile_against: reconcileOn ? reconcileRef.trim() || null : null,
        notes: notes.trim(),
      });
      onClose();
    } catch (ex) {
      setErr(`提交失败: ${(ex as Error).message}`);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <form className="drawer" onClick={(e) => e.stopPropagation()} onSubmit={handleSubmit}>
        <div className="drawer-header">
          <div>
            <h2 style={{ margin: 0, fontSize: 16 }}>
              {cloneSource ? '复制为新回测对照任务' : '手动新建回测任务'}
            </h2>
            <div className="text-muted" style={{ fontSize: 12 }}>
              先写入 GitHub <span className="mono">main/jobs/</span>，再由 Mac mini 本地拉取执行
            </div>
          </div>
          <button type="button" className="btn btn-sm" onClick={onClose} aria-label="关闭">
            <X size={15} />
          </button>
        </div>

        <div className="drawer-body">
          <div>
            <div className="form-label" style={{ marginBottom: 6 }}>一键实验预设模板</div>
            <div className="preset-grid">
              {strategiesData.presets.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  className="preset-btn"
                  onClick={() => applyPreset(p.spec, p.name)}
                >
                  <div style={{ fontWeight: 600, fontSize: 12 }}>{p.name}</div>
                  <div className="text-muted" style={{ fontSize: 11, marginTop: 2 }}>{p.description}</div>
                </button>
              ))}
            </div>
          </div>

          <div className="form-field">
            <label className="form-label" htmlFor="job-strategy">策略文件</label>
            <select
              id="job-strategy"
              className="select"
              value={strategy}
              onChange={(e) => setStrategy(e.target.value)}
            >
              {strategiesData.strategies.map((s) => (
                <option key={s.path} value={s.path}>
                  {s.label} ({s.path})
                </option>
              ))}
            </select>
          </div>

          <div className="form-row-2">
            <div className="form-field">
              <label className="form-label" htmlFor="job-start">开始日期</label>
              <input id="job-start" type="date" className="input mono" value={startDate} onChange={(e) => setStartDate(e.target.value)} required />
            </div>
            <div className="form-field">
              <label className="form-label" htmlFor="job-end">结束日期</label>
              <input id="job-end" type="date" className="input mono" value={endDate} onChange={(e) => setEndDate(e.target.value)} required />
            </div>
          </div>

          <div className="form-row-2">
            <div className="form-field">
              <label className="form-label" htmlFor="job-cash">初始资金 (元)</label>
              <input
                id="job-cash"
                type="number"
                className="input mono"
                min={10000}
                step={10000}
                value={initialCash}
                onChange={(e) => setInitialCash(Number(e.target.value))}
              />
            </div>
            <div className="form-field">
              <label className="form-label" htmlFor="job-benchmark">基准代码</label>
              <input id="job-benchmark" className="input mono" value={benchmark} onChange={(e) => setBenchmark(e.target.value)} />
            </div>
          </div>

          <div className="form-row-2">
            <div className="form-field">
              <label className="form-label" htmlFor="job-price-mode">撮合价格模式</label>
              <select id="job-price-mode" className="select" value={priceMode} onChange={(e) => setPriceMode(e.target.value as 'open' | 'mid')}>
                <option value="open">开盘价 (open · 默认)</option>
                <option value="mid">日内均价近似 (mid)</option>
              </select>
            </div>
            <div className="form-field">
              <label className="form-label" htmlFor="job-id-custom">自定义 job_id (可选)</label>
              <input
                id="job-id-custom"
                className="input mono"
                placeholder="留空生成 YYYY-MM-DD_<16hex>_gui"
                value={jobIdCustom}
                onChange={(e) => setJobIdCustom(e.target.value)}
              />
            </div>
          </div>

          <div className="form-field">
            <label style={{ display: 'inline-flex', alignItems: 'center', gap: 8, fontSize: 13, cursor: 'pointer' }}>
              <input type="checkbox" checked={reconcileOn} onChange={(e) => setReconcileOn(e.target.checked)} />
              启用聚宽官方回测逐笔对账
            </label>
            {reconcileOn && (
              <input
                className="input mono"
                value={reconcileRef}
                onChange={(e) => setReconcileRef(e.target.value)}
                placeholder="track1_live/backtests/v2.19"
              />
            )}
          </div>

          <div style={{ borderTop: '1px solid var(--border)', paddingTop: 12 }}>
            <div className="form-label" style={{ marginBottom: 8 }}>常用参数覆盖快捷填充（会实时写入下方 JSON）</div>
            <div className="form-row-2">
              <div className="form-field">
                <label className="form-label">调仓周期 (rebalance_days)</label>
                <input
                  className="input mono"
                  placeholder="默认 5"
                  value={rebalanceDays}
                  onChange={(e) => {
                    setRebalanceDays(e.target.value);
                    mergeQuickParam('rebalance_days', e.target.value);
                  }}
                />
              </div>
              <div className="form-field">
                <label className="form-label">成长腿门槛 (growth_min_score)</label>
                <input
                  className="input mono"
                  placeholder="默认 0.0 (如 0.02)"
                  value={growthMinScore}
                  onChange={(e) => {
                    setGrowthMinScore(e.target.value);
                    mergeQuickParam('growth_min_score', e.target.value);
                  }}
                />
              </div>
            </div>
            <div className="form-field" style={{ marginTop: 8 }}>
              <label className="form-label">转债固定权重 (conbond_fixed_weight)</label>
              <input
                className="input mono"
                placeholder="默认 0.15 (如 0.10)"
                value={conbondFixedWeight}
                onChange={(e) => {
                  setConbondFixedWeight(e.target.value);
                  mergeQuickParam('conbond_fixed_weight', e.target.value);
                }}
              />
            </div>
          </div>

          <div className="form-field">
            <label className="form-label" htmlFor="job-params">参数覆盖 JSON (`params_override`)</label>
            <textarea
              id="job-params"
              className="textarea"
              value={paramsText}
              onChange={(e) => setParamsText(e.target.value)}
            />
          </div>

          <div className="form-field">
            <label className="form-label" htmlFor="job-notes">实验假设与备注（写入 spec.json，Mac 执行后追加至 runs/index.csv）</label>
            <input
              id="job-notes"
              className="input"
              placeholder="例如：单变量实验 - 成长腿门槛提高至 0.02 消除弱动量单押"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
            />
          </div>

          {err && (
            <div style={{ padding: '8px 12px', borderRadius: 6, background: 'var(--neg-bg)', color: 'var(--neg)', fontSize: 12 }}>
              {err}
            </div>
          )}
        </div>

        <div className="drawer-footer">
          <button type="button" className="btn" onClick={onClose}>取消</button>
          <button type="submit" className="btn btn-primary" disabled={submitting}>
            <Play size={13} /> {submitting ? '正在提交至 GitHub...' : '提交并派发至 Mac mini'}
          </button>
        </div>
      </form>
    </div>
  );
}
