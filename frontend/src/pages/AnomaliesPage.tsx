import React, { useEffect, useState } from 'react';
import { ShieldAlert, AlertTriangle, RefreshCw, Sparkles, CheckCircle2, Info } from 'lucide-react';
import { api } from '../lib/api';
import { formatMoney } from '../lib/format';
import { AnomalyItem } from '../types';

interface AnomaliesPageProps {
  currency: string;
  refreshTick: number;
}

const ALERT_TYPE_LABELS: Record<string, string> = {
  ml_isolation_forest: 'Unusual Pattern',
  unusual_amount: 'Large Charge',
  category_increased: 'Category Spike',
  new_merchant: 'New Merchant',
  increased_frequency: 'Frequent Charges',
  burst_spending: 'Rapid Charges',
};

const SEVERITY_STYLES: Record<string, { card: string; badge: string; icon: string; label: string }> = {
  high: {
    card: 'bg-rose-50 dark:bg-rose-500/[0.07] border-rose-200 dark:border-rose-500/25',
    badge: 'bg-rose-600 text-white dark:bg-rose-500/20 dark:text-rose-300 border border-transparent dark:border-rose-500/30',
    icon: 'text-rose-600 dark:text-rose-400',
    label: 'High Priority',
  },
  medium: {
    card: 'bg-amber-50 dark:bg-amber-500/[0.07] border-amber-200 dark:border-amber-500/25',
    badge: 'bg-amber-600 text-white dark:bg-amber-500/20 dark:text-amber-300 border border-transparent dark:border-amber-500/30',
    icon: 'text-amber-600 dark:text-amber-400',
    label: 'Watch',
  },
  low: {
    card: 'bg-indigo-50 dark:bg-indigo-500/[0.07] border-indigo-200 dark:border-indigo-500/25',
    badge: 'bg-indigo-600 text-white dark:bg-indigo-500/20 dark:text-indigo-300 border border-transparent dark:border-indigo-500/30',
    icon: 'text-indigo-600 dark:text-indigo-400',
    label: 'Notice',
  },
};

export const AnomaliesPage: React.FC<AnomaliesPageProps> = ({ currency, refreshTick }) => {
  const [anomalies, setAnomalies] = useState<AnomalyItem[]>([]);
  const [highCount, setHighCount] = useState(0);
  const [severityFilter, setSeverityFilter] = useState<'all' | 'high' | 'medium' | 'low'>('all');
  const [errorMsg, setErrorMsg] = useState('');
  const [loading, setLoading] = useState(true);

  const loadAlerts = () => {
    setLoading(true);
    setErrorMsg('');
    api
      .request<{ all_anomalies: AnomalyItem[]; total_count: number; high_severity_count: number }>('/anomalies')
      .then((res) => {
        setAnomalies(res.all_anomalies || []);
        setHighCount(res.high_severity_count || 0);
      })
      .catch((err: any) => setErrorMsg(err?.message || 'Unable to load spending alerts right now.'))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadAlerts();
  }, [refreshTick]);

  const filtered = anomalies.filter((a) => severityFilter === 'all' || a.severity === severityFilter);
  const watchCount = anomalies.filter((a) => a.severity === 'medium').length;

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Page Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white tracking-tight">
            Spending Alerts & Protection
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
            Automatic monitoring for unusual charge sizes, category spikes, and unfamiliar merchants
          </p>
        </div>
        <button onClick={loadAlerts} disabled={loading} className="wealth-btn-secondary text-xs flex items-center gap-2">
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
          Refresh Check
        </button>
      </div>

      {/* Summary Strip */}
      <div className="grid sm:grid-cols-3 gap-4">
        <div className="wealth-card p-5">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            Active Alerts
          </div>
          <div className="text-3xl font-bold text-slate-900 dark:text-white tabular-nums mt-1.5">
            {anomalies.length}
          </div>
          <div className="text-xs text-slate-500 dark:text-slate-400 mt-1">Transactions flagged for review</div>
        </div>

        <div className="wealth-card p-5">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            High Priority
          </div>
          <div className="text-3xl font-bold text-rose-600 dark:text-rose-400 tabular-nums mt-1.5">{highCount}</div>
          <div className="text-xs text-slate-500 dark:text-slate-400 mt-1">Unusual pattern or sharp variance</div>
        </div>

        <div className="wealth-card p-5 flex flex-col justify-between">
          <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            Filter Priority ({watchCount} Watch)
          </label>
          <select
            value={severityFilter}
            onChange={(e) => setSeverityFilter(e.target.value as any)}
            className="wealth-input mt-2 rounded-xl px-3.5 py-2 text-sm font-medium"
          >
            <option value="all">All Alerts</option>
            <option value="high">High Priority Only</option>
            <option value="medium">Watch Only</option>
            <option value="low">Notices Only</option>
          </select>
        </div>
      </div>

      {/* Alert List */}
      {errorMsg && (
        <div className="wealth-card p-4 border-rose-500/30 bg-rose-500/10 text-xs font-medium text-rose-700 dark:text-rose-300">
          {errorMsg}
        </div>
      )}
      <div className="wealth-card p-6">
        {loading ? (
          <div className="space-y-3 animate-pulse">
            {[1, 2, 3, 4].map((i) => (
              <div key={i} className="h-16 rounded-2xl bg-slate-100 dark:bg-[#1B1D24]" />
            ))}
          </div>
        ) : filtered.length === 0 ? (
          <div className="py-12 text-center">
            <div className="w-12 h-12 rounded-2xl bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 flex items-center justify-center mx-auto mb-3">
              <CheckCircle2 className="w-6 h-6" />
            </div>
            <h3 className="text-base font-bold text-slate-900 dark:text-white">Everything looks normal</h3>
            <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
              No unusual charges or spending spikes match the selected filter.
            </p>
          </div>
        ) : (
          <div className="space-y-3">
            {filtered.map((a, idx) => {
              const style = SEVERITY_STYLES[a.severity] || SEVERITY_STYLES.low;
              const friendlyType = ALERT_TYPE_LABELS[a.type] || 'Activity Notice';
              const tx = a.transaction;
              const metaBits = [tx?.date, tx?.merchant || a.merchant, tx?.category || a.category].filter(Boolean);
              const amt = typeof tx?.amount === 'number' ? tx.amount : undefined;

              return (
                <div
                  key={`${tx?.hash || a.type}-${idx}`}
                  className={`rounded-2xl border p-4 flex flex-wrap items-center justify-between gap-4 transition ${style.card}`}
                >
                  <div className="flex items-start gap-3.5 min-w-0 flex-1">
                    <div className={`mt-0.5 shrink-0 ${style.icon}`}>
                      {a.severity === 'high' ? (
                        <ShieldAlert className="w-5 h-5" />
                      ) : a.severity === 'medium' ? (
                        <AlertTriangle className="w-5 h-5" />
                      ) : (
                        <Info className="w-5 h-5" />
                      )}
                    </div>
                    <div className="min-w-0">
                      <div className="text-sm font-semibold text-slate-900 dark:text-slate-100 leading-snug">
                        {a.message}
                      </div>
                      {metaBits.length > 0 && (
                        <div className="text-xs text-slate-600 dark:text-slate-400 mt-1 flex flex-wrap items-center gap-1.5">
                          {metaBits.map((bit, bIdx) => (
                            <React.Fragment key={bIdx}>
                              {bIdx > 0 && <span className="opacity-50">•</span>}
                              <span>{bit}</span>
                            </React.Fragment>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>

                  <div className="flex items-center gap-3 shrink-0">
                    {typeof amt === 'number' && (
                      <span className="text-base font-bold text-slate-900 dark:text-white tabular-nums">
                        {formatMoney(amt, currency)}
                      </span>
                    )}
                    <span className={`text-[11px] font-semibold px-3 py-1 rounded-full whitespace-nowrap ${style.badge}`}>
                      {friendlyType}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Protection Note */}
      <div className="wealth-card p-4 flex items-center gap-3 text-xs text-slate-600 dark:text-slate-400">
        <Sparkles className="w-4 h-4 text-indigo-500 dark:text-indigo-400 shrink-0" />
        <span>
          Alerts compare each expense against your personal category history, typical merchant frequency, and monthly averages.
        </span>
      </div>
    </div>
  );
};
