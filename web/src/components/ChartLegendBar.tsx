import { Globe } from 'lucide-react';
import { REFERENCE_INDICES, type LegendChipItem } from '../utils/chartTheme';

interface SeriesLegendBarProps {
  items: LegendChipItem[];
}

export function SeriesLegendBar({ items }: SeriesLegendBarProps) {
  if (!items.length) return null;
  return (
    <div className="series-legend" aria-label="图表曲线图例">
      {items.map((it) => (
        <div key={it.name} className="legend-chip">
          <span
            className={`legend-swatch swatch-${it.pattern}`}
            style={{ '--swatch-color': it.color } as React.CSSProperties}
            aria-hidden="true"
          />
          <span className="legend-name">{it.name}</span>
          {it.valueText !== undefined && (
            <strong className="legend-val mono" style={{ color: it.color }}>
              {it.valueText}
            </strong>
          )}
        </div>
      ))}
    </div>
  );
}

interface ReferenceIndexSelectProps {
  value: string;
  onChange: (code: string) => void;
  loading?: boolean;
  error?: string | null;
  id?: string;
}

export function ReferenceIndexSelect({
  value,
  onChange,
  loading,
  error,
  id = 'ref-index-select',
}: ReferenceIndexSelectProps) {
  const cnList = REFERENCE_INDICES.filter((x) => x.group === 'CN');
  const globalList = REFERENCE_INDICES.filter((x) => x.group === 'GLOBAL');

  return (
    <div className="ref-picker">
      <label htmlFor={id} className="ref-picker-label mono">
        <Globe size={13} />
        <span>REF // 参考指数</span>
      </label>
      <select
        id={id}
        className="select mono ref-picker-select"
        value={value}
        onChange={(e) => onChange(e.target.value)}
      >
        <option value="">不叠加额外参考指数</option>
        <optgroup label="国内核心指数 (A-Share)">
          {cnList.map((idx) => (
            <option key={idx.code} value={idx.code}>
              {idx.name} ({idx.ticker})
            </option>
          ))}
        </optgroup>
        <optgroup label="国际与港股指数 (Global / HK)">
          {globalList.map((idx) => (
            <option key={idx.code} value={idx.code}>
              {idx.name} ({idx.ticker})
            </option>
          ))}
        </optgroup>
      </select>
      {loading && <span className="mono text-muted" style={{ fontSize: 11 }}>加载指数...</span>}
      {error && (
        <span className="mono text-neg" style={{ fontSize: 11 }} title={error}>
          指数拉取失败
        </span>
      )}
    </div>
  );
}
