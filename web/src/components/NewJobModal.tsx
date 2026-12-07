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
  const [priceMode, setPriceMode] = useState<'open' | 'mid' | '10:30' | 'px_1030'>('open');
  const [reconcileOn, setReconcileOn] = useState(true);
  const [reconcileRef, setReconcileRef] = useState('track1_live/backtests/v2.19');
  const [notes, setNotes] = useState('');
  const [jobIdCustom, setJobIdCustom] = useState('');
  const [paramsText, setParamsText] = useState('{}');
  const [err, setErr] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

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
      <form
        className="drawer"
        role="dialog"
        aria-modal="true"
        aria-label={cloneSource ? '复制为新回测对照任务' : '新建回测实验任务'}
        onClick={(e) => e.stopPropagation()}
        onSubmit={handleSubmit}
      >
        <div className="sheet-grabber" aria-hidden="true" />
        <div className="drawer-header">
          <div>
            <h2 style={{ margin: 0, fontSize: 15 }}>
              {cloneSource ? '复制为新回测对照任务' : '新建回测实验任务'}
            </h2>
            <div className="text-muted" style={{ fontSize: 11.5, marginTop: 2 }}>
              写入 GitHub <span className="mono">main/jobs/</span> → Mac mini 自动拉取执行
            </div>
          </div>
          <button type="button" className="btn btn-sm drawer-close-btn" onClick={onClose} aria-label="关闭">
            <X size={16} />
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
                  <div style={{ fontWeight: 600, fontSize: 12.5 }}>{p.name}</div>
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
                  {s.label} ({s.path.split('/').pop()})
                </option>
              ))}
            </select>
          </div>

          <div className="form-row-2 mobile-keep-2col">
            <div className="form-field">
              <label className="form-label" htmlFor="job-start">开始日期</label>
              <input id="job-start" type="date" className="input mono" value={startDate} onChange={(e) => setStartDate(e.target.value)} required />
            </div>
            <div className="form-field">
              <label className="form-label" htmlFor="job-end">结束日期</label>
              <input id="job-end" type="date" className="input mono" value={endDate} onChange={(e) => setEndDate(e.target.value)} required />
            </div>
          </div>

          <div className="form-row-2 mobile-keep-2col">
            <div className="form-field">
              <label className="form-label" htmlFor="job-cash">初始资金 (元)</label>
              <input
                id="job-cash"
                type="number"
                inputMode="numeric"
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
              <select
                id="job-price-mode"
                className="select"
                value={priceMode}
                onChange={(e) => setPriceMode(e.target.value as 'open' | 'mid' | '10:30' | 'px_1030')}
              >
                <option value="open">开盘价 (open · 默认无未来函数)</option>
                <option value="10:30">10:30 截面优先 (缺分钟列自动回退 open)</option>
                <option value="mid">日内均价近似 (mid · 仅限关闭防未来研究)</option>
              </select>
            </div>
            <div className="form-field">
              <label className="form-label" htmlFor="job-id-custom">自定义 job_id (可选)</label>
              <input
                id="job-id-custom"
                className="input mono"
                placeholder="留空自动生成短标识"
                value={jobIdCustom}
                onChange={(e) => setJobIdCustom(e.target.value)}
              />
            </div>
          </div>

          <div className="form-field">
            <label className="checkbox-row">
              <input type="checkbox" checked={reconcileOn} onChange={(e) => setReconcileOn(e.target.checked)} />
              <span>启用聚宽官方回测逐笔对账</span>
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
            <div className="form-label" style={{ marginBottom: 8 }}>单变量常用参数快捷覆盖（实时同步下方 JSON）</div>
            <div className="form-row-2 mobile-keep-2col">
              <div className="form-field">
                <label className="form-label">调仓周期 (rebalance_days)</label>
                <input
                  className="input mono"
                  inputMode="numeric"
                  placeholder="默认 5"
                  value={rebalanceDays}
                  onChange={(e) => {
                    setRebalanceDays(e.target.value);
                    mergeQuickParam('rebalance_days', e.target.value);
                  }}
                />
              </div>
              <div className="form-field">
                <label className="form-label">成长门槛 (growth_min_score)</label>
                <input
                  className="input mono"
                  inputMode="decimal"
                  placeholder="默认 0.0"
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
                inputMode="decimal"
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
            <label className="form-label" htmlFor="job-notes">实验假设与备注</label>
            <input
              id="job-notes"
              className="input"
              placeholder="例如：单变量实验 - 成长腿门槛提高至 0.02"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
            />
          </div>

          {err && <div className="alert-box alert-danger">{err}</div>}
        </div>

        <div className="drawer-footer">
          <button type="button" className="btn drawer-btn-cancel" onClick={onClose}>取消</button>
          <button type="submit" className="btn btn-primary drawer-btn-submit" disabled={submitting}>
            <Play size={14} /> {submitting ? '正在派发...' : '提交并派发至 Mac mini'}
          </button>
        </div>
      </form>
    </div>
  );
}
