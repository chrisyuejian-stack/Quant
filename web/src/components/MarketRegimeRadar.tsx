import { useMemo } from 'react';
import { Compass, Layers, Shield, Zap } from 'lucide-react';
import type { NextOpenPreview, PaperHealthReport, PaperHolding } from '../types';
import { buildMarketRegimeDigest, type DiagnosticCheckItem } from '../utils/marketRadar';

interface MarketRegimeRadarProps {
  holdings: Array<Pick<PaperHolding, 'code' | 'name' | 'weight_pct'>>;
  cashPct: number;
  health: PaperHealthReport | null;
  nextPreview: NextOpenPreview | null;
}

function levelColor(level: DiagnosticCheckItem['level']): { text: string; bg: string; border: string } {
  if (level === 'warn') {
    return {
      text: '#f87171',
      bg: 'rgba(239, 68, 68, 0.12)',
      border: 'rgba(239, 68, 68, 0.34)',
    };
  }
  if (level === 'watch') {
    return {
      text: '#fbbf24',
      bg: 'rgba(245, 158, 11, 0.12)',
      border: 'rgba(245, 158, 11, 0.32)',
    };
  }
  return {
    text: '#34d399',
    bg: 'rgba(16, 185, 129, 0.10)',
    border: 'rgba(16, 185, 129, 0.28)',
  };
}

export function MarketRegimeRadar({
  holdings,
  cashPct,
  health,
  nextPreview,
}: MarketRegimeRadarProps) {
  const digest = useMemo(
    () =>
      buildMarketRegimeDigest({
        holdings,
        cashPct,
        health,
        nextPreview,
      }),
    [holdings, cashPct, health, nextPreview],
  );

  const postureStyle =
    digest.postureTone === 'offense'
      ? { color: '#38bdf8', bg: 'rgba(56, 189, 248, 0.14)', border: 'rgba(56, 189, 248, 0.35)', Icon: Zap }
      : digest.postureTone === 'defense'
        ? { color: '#34d399', bg: 'rgba(16, 185, 129, 0.14)', border: 'rgba(16, 185, 129, 0.35)', Icon: Shield }
        : { color: '#a78bfa', bg: 'rgba(167, 139, 250, 0.14)', border: 'rgba(167, 139, 250, 0.35)', Icon: Compass };

  const PostureIcon = postureStyle.Icon;

  return (
    <div
      style={{
        marginBottom: 14,
        padding: '12px 14px',
        borderRadius: 8,
        background: 'rgba(15, 23, 42, 0.55)',
        border: '1px solid var(--border-subtle, rgba(148,163,184,0.18))',
      }}
    >
      {/* Headline & Plain-Language Action Guidance */}
      <div
        style={{
          display: 'flex',
          alignItems: 'flex-start',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: 10,
          marginBottom: 10,
        }}
      >
        <div style={{ flex: '1 1 320px', minWidth: 0 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap', marginBottom: 4 }}>
            <span
              className="mono"
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: 5,
                padding: '2px 8px',
                borderRadius: 999,
                fontSize: 11,
                fontWeight: 700,
                color: postureStyle.color,
                background: postureStyle.bg,
                border: `1px solid ${postureStyle.border}`,
              }}
            >
              <PostureIcon size={12} />
              {digest.postureTag}
            </span>
            <span style={{ fontSize: 13.5, fontWeight: 700, color: 'var(--text-primary, #f8fafc)' }}>
              {digest.headline}
            </span>
          </div>
          <div style={{ fontSize: 12, color: '#cbd5e1', lineHeight: 1.55 }}>
            {digest.actionGuidance}
          </div>
        </div>

        <div
          className="mono"
          style={{
            display: 'flex',
            gap: 12,
            padding: '6px 10px',
            borderRadius: 6,
            background: 'rgba(2, 6, 23, 0.55)',
            border: '1px solid rgba(148, 163, 184, 0.14)',
            fontSize: 11.5,
            flexShrink: 0,
          }}
        >
          <div>
            <div className="text-muted" style={{ fontSize: 10 }}>风险进攻敞口</div>
            <div style={{ fontWeight: 700, color: '#38bdf8' }}>{digest.riskExposurePct.toFixed(1)}%</div>
          </div>
          <div style={{ width: 1, background: 'rgba(148,163,184,0.18)' }} />
          <div>
            <div className="text-muted" style={{ fontSize: 10 }}>债/短融防守盾</div>
            <div style={{ fontWeight: 700, color: '#34d399' }}>{digest.defensivePct.toFixed(1)}%</div>
          </div>
        </div>
      </div>

      {/* 5-Bucket Stacked Allocation Bar & Radar */}
      <div style={{ marginBottom: 12 }}>
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            flexWrap: 'wrap',
            gap: 6,
            marginBottom: 5,
          }}
        >
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5, fontSize: 11.5, fontWeight: 600, color: '#e2e8f0' }}>
            <Layers size={12} className="text-accent" />
            五大资产桶姿态分布（当前仓位 vs 策略目标）
          </span>
          <span className="text-muted mono" style={{ fontSize: 10.5 }}>
            {digest.subline}
          </span>
        </div>

        <div
          style={{
            display: 'flex',
            height: 10,
            width: '100%',
            borderRadius: 999,
            overflow: 'hidden',
            background: 'rgba(15, 23, 42, 0.85)',
            marginBottom: 8,
          }}
        >
          {digest.buckets.map((b) =>
            b.currentWeightPct > 0.2 ? (
              <div
                key={b.key}
                title={`${b.label}：当前 ${b.currentWeightPct.toFixed(1)}%${b.targetWeightPct !== null ? ` / 目标 ${b.targetWeightPct.toFixed(1)}%` : ''}`}
                style={{
                  width: `${Math.min(100, b.currentWeightPct)}%`,
                  background: b.color,
                  transition: 'width 0.3s ease',
                }}
              />
            ) : null,
          )}
        </div>

        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))',
            gap: 6,
          }}
        >
          {digest.buckets.map((b) => {
            const hasDelta = b.deltaWeightPct !== null && Math.abs(b.deltaWeightPct) >= 1.0;
            const topHoldings = b.holdings.slice(0, 3);
            return (
              <div
                key={b.key}
                style={{
                  padding: '7px 9px',
                  borderRadius: 6,
                  background: 'rgba(2, 6, 23, 0.45)',
                  border: '1px solid rgba(148, 163, 184, 0.14)',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 4 }}>
                  <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5, fontSize: 11.5, fontWeight: 600 }}>
                    <span
                      style={{
                        width: 7,
                        height: 7,
                        borderRadius: '50%',
                        background: b.color,
                        display: 'inline-block',
                        flexShrink: 0,
                      }}
                    />
                    {b.shortLabel}
                  </span>
                  <span className="mono" style={{ fontSize: 12, fontWeight: 700, color: b.currentWeightPct > 0 ? '#f8fafc' : '#64748b' }}>
                    {b.currentWeightPct.toFixed(1)}%
                  </span>
                </div>
                {b.targetWeightPct !== null && (
                  <div className="mono text-muted" style={{ fontSize: 10, marginTop: 2 }}>
                    目标 {b.targetWeightPct.toFixed(1)}%
                    {hasDelta && (
                      <span
                        style={{
                          marginLeft: 4,
                          color: (b.deltaWeightPct || 0) > 0 ? '#34d399' : '#f87171',
                        }}
                      >
                        ({(b.deltaWeightPct || 0) > 0 ? '+' : ''}
                        {(b.deltaWeightPct || 0).toFixed(1)}%)
                      </span>
                    )}
                  </div>
                )}
                <div
                  className="text-muted"
                  style={{
                    fontSize: 10.5,
                    marginTop: 4,
                    lineHeight: 1.35,
                    whiteSpace: 'nowrap',
                    overflow: 'hidden',
                    textOverflow: 'ellipsis',
                  }}
                  title={b.holdings.map((h) => `${h.name} ${h.weightPct.toFixed(1)}%`).join(' · ')}
                >
                  {topHoldings.length > 0
                    ? topHoldings.map((h) => `${h.name.replace(/ETF.*/, '')} ${h.weightPct.toFixed(0)}%`).join(' · ')
                    : b.key === 'cash_shield'
                      ? '现金安全垫'
                      : '当前空仓'}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* 4 Plain-Language Market Diagnostic Checks */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
          gap: 8,
        }}
      >
        {digest.checks.map((c) => {
          const st = levelColor(c.level);
          return (
            <div
              key={c.key}
              style={{
                padding: '8px 10px',
                borderRadius: 6,
                background: 'rgba(2, 6, 23, 0.45)',
                border: `1px solid ${st.border}`,
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 6, marginBottom: 4 }}>
                <span style={{ fontSize: 11.5, fontWeight: 600, color: '#e2e8f0' }}>{c.title}</span>
                <span
                  className="mono"
                  style={{
                    fontSize: 10,
                    fontWeight: 700,
                    padding: '1px 6px',
                    borderRadius: 4,
                    color: st.text,
                    background: st.bg,
                  }}
                >
                  {c.badge}
                </span>
              </div>
              <div style={{ fontSize: 11.5, color: '#cbd5e1', lineHeight: 1.45 }}>
                {c.summary}
              </div>
              {typeof c.gaugePct === 'number' && (
                <div
                  style={{
                    marginTop: 6,
                    height: 4,
                    borderRadius: 999,
                    background: 'rgba(148, 163, 184, 0.16)',
                    overflow: 'hidden',
                  }}
                >
                  <div
                    style={{
                      width: `${Math.min(100, Math.max(4, c.gaugePct))}%`,
                      height: '100%',
                      background: st.text,
                      borderRadius: 999,
                    }}
                  />
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
