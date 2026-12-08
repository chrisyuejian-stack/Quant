import { useEffect, useMemo, useState } from 'react';
import { Play, Plus, X } from 'lucide-react';
import type { JobRecord, JobSpec, StrategiesResponse, StrategyItem, StrategyParamField } from '../types';

interface NewJobModalProps {
  open: boolean;
  onClose: () => void;
  strategiesData: StrategiesResponse;
  cloneSource: JobRecord | null;
  onSubmit: (spec: Omit<JobSpec, 'job_id'> & { job_id?: string }) => Promise<void>;
}

const FALLBACK_V219_PARAMS: StrategyParamField[] = [
  { key: 'rebalance_days', label: '调仓周期 (rebalance_days)', type: 'int', placeholder: '默认 5' },
  { key: 'growth_min_score', label: '成长门槛 (growth_min_score)', type: 'float', placeholder: '默认 0.0' },
  { key: 'conbond_fixed_weight', label: '转债固定权重 (conbond_fixed_weight)', type: 'float', placeholder: '默认 0.15 (如 0.10)' },
];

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
  const [quickDrafts, setQuickDrafts] = useState<Record<string, string>>({});
  const [customKey, setCustomKey] = useState('');
  const [customVal, setCustomVal] = useState('');
  const [err, setErr] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const selectedMeta = useMemo<StrategyItem | undefined>(
    () => strategiesData.strategies.find((s) => s.path === strategy),
    [strategiesData.strategies, strategy],
  );

  const track1Strategies = useMemo(
    () => strategiesData.strategies.filter((s) => (s.track || (s.path.startsWith('track2_research/') ? 'track2' : 'track1')) === 'track1'),
    [strategiesData.strategies],
  );
  const track2Strategies = useMemo(
    () => strategiesData.strategies.filter((s) => (s.track || (s.path.startsWith('track2_research/') ? 'track2' : 'track1')) === 'track2'),
    [strategiesData.strategies],
  );

  const activeParamsSchema = useMemo<StrategyParamField[]>(() => {
    if (selectedMeta?.params && selectedMeta.params.length > 0) {
      return selectedMeta.params;
    }
    if (/adaptive_satellite_v\d/i.test(strategy)) {
      return FALLBACK_V219_PARAMS;
    }
    return [];
  }, [selectedMeta, strategy]);

  const activePresets = useMemo(() => {
    if (selectedMeta?.presets && selectedMeta.presets.length > 0) {
      return selectedMeta.presets;
    }
    if (/adaptive_satellite_v2\.19/i.test(strategy)) {
      return strategiesData.presets;
    }
    return [];
  }, [selectedMeta, strategy, strategiesData.presets]);

  useEffect(() => {
    if (!open) return;
    setErr(null);
    setCustomKey('');
    setCustomVal('');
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
      const po = cloneSource.params_override || {};
      setParamsText(JSON.stringify(po, null, 2));
      setQuickDrafts(
        Object.fromEntries(Object.entries(po).map(([k, v]) => [k, String(v)])),
      );
    } else {
      const firstStrat =
        strategiesData.strategies.find((s) => s.path === strategy) ||
        strategiesData.strategies[0];
      if (firstStrat) {
        setStrategy(firstStrat.path);
        setBenchmark(firstStrat.benchmark || (/adaptive_satellite/i.test(firstStrat.path) ? '000852.XSHG' : '000300.XSHG'));
        setPriceMode(firstStrat.price_mode || 'open');
        const rec = firstStrat.reconcile_against ?? (/adaptive_satellite_v2\.19/i.test(firstStrat.path) ? 'track1_live/backtests/v2.19' : null);
        setReconcileOn(Boolean(rec));
        if (rec) setReconcileRef(rec);
      }
      setJobIdCustom('');
      setNotes('');
      setParamsText('{}');
      setQuickDrafts({});
    }
  }, [open, cloneSource]);

  if (!open) return null;

  function handleStrategyChange(nextPath: string) {
    setStrategy(nextPath);
    const meta = strategiesData.strategies.find((s) => s.path === nextPath);
    const nextBm = meta?.benchmark || (/adaptive_satellite/i.test(nextPath) ? '000852.XSHG' : '000300.XSHG');
    setBenchmark(nextBm);
    if (meta?.price_mode) setPriceMode(meta.price_mode);
    const rec = meta?.reconcile_against !== undefined
      ? meta.reconcile_against
      : /adaptive_satellite_v2\.19/i.test(nextPath)
        ? 'track1_live/backtests/v2.19'
        : null;
    setReconcileOn(Boolean(rec));
    if (rec) setReconcileRef(rec);
    setQuickDrafts({});
    setParamsText('{}');
  }

  function applyPreset(presetSpec: Partial<JobSpec>, name: string) {
    if (presetSpec.strategy) setStrategy(presetSpec.strategy);
    if (presetSpec.start_date) setStartDate(presetSpec.start_date);
    if (presetSpec.end_date) setEndDate(presetSpec.end_date);
    if (presetSpec.initial_cash) setInitialCash(presetSpec.initial_cash);
    if (presetSpec.benchmark) setBenchmark(presetSpec.benchmark);
    if (presetSpec.price_mode) setPriceMode(presetSpec.price_mode);
    setReconcileOn(Boolean(presetSpec.reconcile_against));
    if (presetSpec.reconcile_against) setReconcileRef(presetSpec.reconcile_against);
    const po = presetSpec.params_override || {};
    setParamsText(JSON.stringify(po, null, 2));
    setQuickDrafts(Object.fromEntries(Object.entries(po).map(([k, v]) => [k, String(v)])));
    setNotes(name);
  }

  function parseTypedValue(rawVal: string, fieldType?: StrategyParamField['type']): unknown {
    const trimmed = rawVal.trim();
    if (fieldType === 'boolean') {
      return trimmed === 'true';
    }
    if (fieldType === 'int') {
      const n = parseInt(trimmed, 10);
      return Number.isNaN(n) ? trimmed : n;
    }
    if (fieldType === 'float') {
      const n = Number(trimmed);
      return Number.isNaN(n) ? trimmed : n;
    }
    if (fieldType === 'string') {
      return trimmed;
    }
    if (trimmed === 'true') return true;
    if (trimmed === 'false') return false;
    const num = Number(trimmed);
    return !Number.isNaN(num) && trimmed !== '' ? num : trimmed;
  }

  function mergeQuickParam(key: string, rawVal: string, fieldType?: StrategyParamField['type']) {
    setQuickDrafts((prev) => ({ ...prev, [key]: rawVal }));
    try {
      const cur = JSON.parse(paramsText || '{}') as Record<string, unknown>;
      if (rawVal.trim() === '') {
        delete cur[key];
      } else {
        cur[key] = parseTypedValue(rawVal, fieldType);
      }
      setParamsText(JSON.stringify(cur, null, 2));
      setErr(null);
    } catch {
      setErr('下方参数 JSON 格式不合法，请先修正后再使用快捷表单');
    }
  }

  function handleInjectCustomKv() {
    const k = customKey.trim();
    if (!k) return;
    mergeQuickParam(k, customVal);
    setCustomKey('');
    setCustomVal('');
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
        benchmark: benchmark.trim() || '000300.XSHG',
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
              {cloneSource ? '复制为新回测对照任务' : '新建量化研究 / 回测实验'}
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
          <div className="form-field">
            <label className="form-label" htmlFor="job-strategy">研究主线与策略文件</label>
            <select
              id="job-strategy"
              className="select"
              value={strategy}
              onChange={(e) => handleStrategyChange(e.target.value)}
            >
              {track1Strategies.length > 0 && (
                <optgroup label="Track 1 · 实盘主线策略">
                  {track1Strategies.map((s) => (
                    <option key={s.path} value={s.path}>
                      {s.label} ({s.path.split('/').pop()})
                    </option>
                  ))}
                </optgroup>
              )}
              {track2Strategies.length > 0 && (
                <optgroup label="Track 2 · 新想法实验室">
                  {track2Strategies.map((s) => (
                    <option key={s.path} value={s.path}>
                      [{s.idea_group || 'lab'}] {s.label} ({s.path.split('/').pop()})
                    </option>
                  ))}
                </optgroup>
              )}
              {track1Strategies.length === 0 && track2Strategies.length === 0 && (
                <option value={strategy}>{strategy}</option>
              )}
            </select>
            {selectedMeta && (
              <div className="text-muted" style={{ fontSize: 11.5, display: 'flex', flexWrap: 'wrap', gap: 6, marginTop: 2 }}>
                <span className="badge badge-queued">
                  {selectedMeta.track === 'track2' ? `T2 · ${selectedMeta.idea_group || '新想法'}` : 'T1 · 实盘主线'}
                </span>
                {selectedMeta.category && <span className="badge badge-uploading">{selectedMeta.category}</span>}
                {selectedMeta.description && <span>{selectedMeta.description}</span>}
              </div>
            )}
          </div>

          {activePresets.length > 0 && (
            <div>
              <div className="form-label" style={{ marginBottom: 6 }}>当前策略实验预设</div>
              <div className="preset-grid">
                {activePresets.map((p) => (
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
          )}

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
              <span>启用聚宽官方导出基准对账（可选）</span>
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
            <div className="form-label" style={{ marginBottom: 8 }}>
              {activeParamsSchema.length > 0
                ? '当前策略声明参数快捷覆盖（实时同步下方 JSON）'
                : '任意策略 g.* 参数键值快捷注入（免手写大括号）'}
            </div>

            {activeParamsSchema.length > 0 && (
              <div className="form-row-2 mobile-keep-2col" style={{ marginBottom: 10 }}>
                {activeParamsSchema.map((field) => (
                  <div key={field.key} className="form-field">
                    <label className="form-label">{field.label}</label>
                    {field.type === 'boolean' ? (
                      <select
                        className="select mono"
                        value={quickDrafts[field.key] ?? ''}
                        onChange={(e) => mergeQuickParam(field.key, e.target.value, 'boolean')}
                      >
                        <option value="">(保持默认)</option>
                        <option value="true">True</option>
                        <option value="false">False</option>
                      </select>
                    ) : field.type === 'select' && field.options ? (
                      <select
                        className="select mono"
                        value={quickDrafts[field.key] ?? ''}
                        onChange={(e) => mergeQuickParam(field.key, e.target.value)}
                      >
                        <option value="">(保持默认)</option>
                        {field.options.map((opt) => (
                          <option key={String(opt.value)} value={String(opt.value)}>
                            {opt.label}
                          </option>
                        ))}
                      </select>
                    ) : (
                      <input
                        className="input mono"
                        inputMode={field.type === 'int' ? 'numeric' : field.type === 'float' ? 'decimal' : undefined}
                        placeholder={field.placeholder || (field.default !== undefined ? `默认 ${field.default}` : field.key)}
                        value={quickDrafts[field.key] ?? ''}
                        onChange={(e) => mergeQuickParam(field.key, e.target.value, field.type)}
                      />
                    )}
                  </div>
                ))}
              </div>
            )}

            <div className="kv-inject-row">
              <input
                className="input mono"
                placeholder="参数名 (如 target_vol)"
                value={customKey}
                onChange={(e) => setCustomKey(e.target.value)}
              />
              <input
                className="input mono"
                placeholder="参数值 (如 0.12)"
                value={customVal}
                onChange={(e) => setCustomVal(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') {
                    e.preventDefault();
                    handleInjectCustomKv();
                  }
                }}
              />
              <button
                type="button"
                className="btn btn-sm"
                disabled={!customKey.trim()}
                onClick={handleInjectCustomKv}
              >
                <Plus size={13} /> 填入
              </button>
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
            <label className="form-label" htmlFor="job-notes">研究假设与实验备注</label>
            <input
              id="job-notes"
              className="input"
              placeholder="例如：单变量实验 / 多资产风险平价回看期 20 vs 60"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
            />
          </div>

          {err && <div className="alert-box alert-danger">{err}</div>}
        </div>

        <div className="drawer-footer">
          <button type="button" className="btn drawer-btn-cancel" onClick={onClose}>
            取消
          </button>
          <button type="submit" className="btn btn-primary drawer-btn-submit" disabled={submitting}>
            <Play size={14} /> {submitting ? '正在提交...' : '提交并派发至 Mac mini'}
          </button>
        </div>
      </form>
    </div>
  );
}
