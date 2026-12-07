import React, { useEffect, useState } from 'react';
import { Plus, Trash2, AlertTriangle, CheckCircle2, Sparkles } from 'lucide-react';
import { api } from '../lib/api';
import { formatMoney } from '../lib/format';
import { BudgetStatus } from '../types';

interface BudgetsPageProps {
  currency: string;
  refreshTick: number;
  onDataChanged: () => void;
}

const CATEGORIES = [
  'Food',
  'Shopping',
  'Housing',
  'Transportation',
  'Bills & Utilities',
  'Subscriptions',
  'Entertainment',
  'Healthcare',
  'Health & Fitness',
  'Travel',
  'Other',
];

export const BudgetsPage: React.FC<BudgetsPageProps> = ({ currency, refreshTick, onDataChanged }) => {
  const [budgets, setBudgets] = useState<BudgetStatus[]>([]);
  const [alerts, setAlerts] = useState<any[]>([]);
  const [recommendations, setRecommendations] = useState<any[]>([]);
  const [errorMsg, setErrorMsg] = useState('');
  const [loading, setLoading] = useState(true);

  const [category, setCategory] = useState('Food');
  const [amount, setAmount] = useState('15000');
  const [period, setPeriod] = useState<'monthly' | 'weekly' | 'yearly'>('monthly');
  const [threshold, setThreshold] = useState('80');

  const fetchBudgets = () => {
    setLoading(true);
    setErrorMsg('');
    api
      .request<{ budgets: BudgetStatus[]; alerts: any[]; recommendations: any[] }>('/budgets')
      .then((res) => {
        setBudgets(res.budgets || []);
        setAlerts(res.alerts || []);
        setRecommendations(res.recommendations || []);
      })
      .catch((err: any) => setErrorMsg(err?.message || 'Unable to load budgets right now.'))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    fetchBudgets();
  }, [refreshTick]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    const num = parseFloat(amount);
    const thr = Math.min(100, Math.max(10, parseFloat(threshold) || 80)) / 100;
    if (isNaN(num) || num <= 0) return;

    try {
      setErrorMsg('');
      await api.request('/budgets', {
        method: 'POST',
        body: JSON.stringify({
          category,
          amount: num,
          period,
          alert_threshold: thr,
          currency,
        }),
      });
      onDataChanged();
      fetchBudgets();
    } catch (err: any) {
      setErrorMsg(err?.message || 'Could not create budget.');
    }
  };

  const applyRecommendation = async (rec: any) => {
    try {
      setErrorMsg('');
      await api.request('/budgets', {
        method: 'POST',
        body: JSON.stringify({
          category: rec.category,
          amount: rec.recommended_amount,
          period: 'monthly',
          alert_threshold: 0.8,
          currency,
        }),
      });
      onDataChanged();
      fetchBudgets();
    } catch (err: any) {
      setErrorMsg(err?.message || 'Could not apply budget limit.');
    }
  };

  const handleDelete = async (id: string) => {
    try {
      setErrorMsg('');
      await api.request(`/budgets/${id}`, { method: 'DELETE' });
      onDataChanged();
      fetchBudgets();
    } catch (err: any) {
      setErrorMsg(err?.message || 'Could not delete budget.');
    }
  };

  const totalBudgeted = budgets.reduce((s, b) => s + b.budget_amount, 0);
  const totalSpent = budgets.reduce((s, b) => s + b.spent_amount, 0);

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Header */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white tracking-tight">
            Budgets & Spending Limits
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
            Track category limits against live spending with automated threshold notifications
          </p>
        </div>
        {budgets.length > 0 && (
          <div className="px-4 py-2 rounded-full bg-white dark:bg-[#15161B] border border-slate-200 dark:border-white/[0.07] text-xs font-medium text-slate-600 dark:text-slate-300">
            Used{' '}
            <strong className="text-slate-900 dark:text-white tabular-nums">{formatMoney(totalSpent, currency)}</strong> of{' '}
            <strong className="text-slate-900 dark:text-white tabular-nums">{formatMoney(totalBudgeted, currency)}</strong>
          </div>
        )}
      </div>

      {/* Budget Alert Strip */}
      {errorMsg && (
        <div className="wealth-card p-4 border-rose-500/30 bg-rose-500/10 text-xs font-medium text-rose-700 dark:text-rose-300">
          {errorMsg}
        </div>
      )}
      {alerts.length > 0 && (
        <div className="space-y-2">
          {alerts.map((al, i) => (
            <div
              key={i}
              className={`rounded-2xl px-4 py-3 border flex items-center gap-3 text-sm font-medium ${
                al.severity === 'high'
                  ? 'bg-rose-50 dark:bg-rose-500/[0.08] border-rose-200 dark:border-rose-500/25 text-rose-800 dark:text-rose-200'
                  : 'bg-amber-50 dark:bg-amber-500/[0.08] border-amber-200 dark:border-amber-500/25 text-amber-800 dark:text-amber-200'
              }`}
            >
              <AlertTriangle className="w-4 h-4 shrink-0" />
              <span>{al.message}</span>
            </div>
          ))}
        </div>
      )}

      {/* Create Budget Card */}
      <form onSubmit={handleCreate} className="wealth-card p-5">
        <h2 className="text-sm font-bold text-slate-900 dark:text-white mb-4">Create Category Budget</h2>
        <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-3">
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="wealth-input rounded-xl px-3.5 py-2.5 text-sm"
          >
            {CATEGORIES.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
          <input
            type="number"
            min="1"
            step="1"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            placeholder={`Limit (${currency})`}
            className="wealth-input rounded-xl px-3.5 py-2.5 text-sm"
            required
          />
          <select
            value={period}
            onChange={(e) => setPeriod(e.target.value as any)}
            className="wealth-input rounded-xl px-3.5 py-2.5 text-sm"
          >
            <option value="monthly">Monthly</option>
            <option value="weekly">Weekly</option>
            <option value="yearly">Yearly</option>
          </select>
          <div className="relative">
            <input
              type="number"
              min="10"
              max="100"
              value={threshold}
              onChange={(e) => setThreshold(e.target.value)}
              className="wealth-input w-full rounded-xl px-3.5 py-2.5 text-sm pr-14"
            />
            <span className="text-[11px] text-slate-400 absolute right-3 top-1/2 -translate-y-1/2">% alert</span>
          </div>
          <button type="submit" className="wealth-btn-primary text-sm flex items-center justify-center gap-1.5 py-2.5">
            <Plus className="w-4 h-4" /> Set Limit
          </button>
        </div>
      </form>

      {/* Active Budgets Grid */}
      {loading ? (
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4 animate-pulse">
          {[1, 2, 3].map((i) => (
            <div key={i} className="h-36 wealth-card" />
          ))}
        </div>
      ) : budgets.length === 0 ? (
        <div className="wealth-card p-10 text-center text-sm text-slate-500 dark:text-slate-400">
          No active budgets configured yet. Create one above or adopt a tailored limit below.
        </div>
      ) : (
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {budgets.map((b) => {
            const pct = Math.min(100, b.utilization_pct);
            const barColor =
              b.status === 'exceeded'
                ? 'bg-rose-500'
                : b.status === 'warning'
                  ? 'bg-amber-500'
                  : 'bg-[#4ADE80]';
            return (
              <div key={b.budget_id} className="wealth-card p-5 flex flex-col justify-between gap-4">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      <h3 className="text-base font-bold text-slate-900 dark:text-white">{b.category}</h3>
                      <span className="text-[10px] uppercase tracking-wider px-2 py-0.5 rounded-full bg-slate-100 dark:bg-[#1B1D24] text-slate-500 dark:text-slate-400">
                        {b.period}
                      </span>
                    </div>
                    <div className="text-xs text-slate-500 dark:text-slate-400 mt-1 tabular-nums">
                      Spent {formatMoney(b.spent_amount, b.currency || currency)} of{' '}
                      {formatMoney(b.budget_amount, b.currency || currency)}
                    </div>
                  </div>
                  <button
                    onClick={() => handleDelete(b.budget_id)}
                    className="p-1.5 rounded-lg text-slate-400 hover:text-rose-500 hover:bg-rose-500/10 transition"
                    title="Delete budget"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>

                <div>
                  <div className="h-2.5 w-full rounded-full bg-slate-100 dark:bg-[#1B1D24] overflow-hidden">
                    <div className={`h-full rounded-full transition-all ${barColor}`} style={{ width: `${pct}%` }} />
                  </div>
                  <div className="flex items-center justify-between text-xs mt-2">
                    <span
                      className={`font-semibold tabular-nums ${
                        b.status === 'exceeded'
                          ? 'text-rose-600 dark:text-rose-400'
                          : b.status === 'warning'
                            ? 'text-amber-600 dark:text-amber-400'
                            : 'text-emerald-600 dark:text-emerald-400'
                      }`}
                    >
                      {b.utilization_pct.toFixed(1)}% utilized
                    </span>
                    <span className="text-slate-500 dark:text-slate-400 tabular-nums">
                      {formatMoney(b.remaining_amount, b.currency || currency)} left
                    </span>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Tailored Category Recommendations */}
      {recommendations.length > 0 && (
        <div className="wealth-card p-6">
          <div className="flex items-center gap-2 mb-4">
            <Sparkles className="w-4 h-4 text-indigo-500 dark:text-indigo-400" />
            <h2 className="text-base font-bold text-slate-900 dark:text-white">Suggested Category Budgets</h2>
          </div>
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {recommendations.slice(0, 6).map((rec, i) => (
              <div
                key={i}
                className="p-4 rounded-2xl bg-slate-100/80 dark:bg-[#1B1D24] border border-slate-200 dark:border-white/[0.06] flex flex-col justify-between gap-3"
              >
                <div>
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-sm text-slate-900 dark:text-white">{rec.category}</span>
                    <span className="text-xs font-bold text-indigo-600 dark:text-indigo-400 tabular-nums">
                      {formatMoney(rec.recommended_amount, currency)}
                    </span>
                  </div>
                  <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">{rec.rationale}</p>
                </div>
                {rec.type === 'new_budget' && (
                  <button
                    onClick={() => applyRecommendation(rec)}
                    className="wealth-btn-secondary text-xs py-1.5 flex items-center justify-center gap-1.5"
                  >
                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500" /> Apply Suggested Limit
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
