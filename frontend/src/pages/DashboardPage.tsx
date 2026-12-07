import React, { useEffect, useState } from 'react';
import {
  ResponsiveContainer, AreaChart, Area, XAxis, YAxis, Tooltip, CartesianGrid,
  BarChart, Bar, Cell, PieChart, Pie, LabelList,
} from 'recharts';
import {
  TrendingUp, TrendingDown, Wallet, HeartPulse, Sparkles, ArrowUpRight,
  Database, Download, Calendar, Layers, ShieldCheck,
} from 'lucide-react';
import { api } from '../lib/api';
import { formatMoney, formatCompactMoney } from '../lib/format';
import { Insight, NavTab, User } from '../types';
import { ChartTooltip } from '../components/ChartTooltip';

interface DashboardPageProps {
  user: User;
  currency: string;
  refreshTick: number;
  onNavigate: (tab: NavTab) => void;
  onDataChanged: () => void;
}

const CHART_COLORS = ['#6366F1', '#22D38B', '#F59E0B', '#3B82F6', '#EC4899', '#14B8A6', '#64748B'];

export const DashboardPage: React.FC<DashboardPageProps> = ({
  user,
  currency,
  refreshTick,
  onNavigate,
  onDataChanged,
}) => {
  const [overview, setOverview] = useState<any>(null);
  const [sankey, setSankey] = useState<any>(null);
  const [insights, setInsights] = useState<Insight[]>([]);
  const [errorMsg, setErrorMsg] = useState('');
  const [loading, setLoading] = useState(true);
  const [loadingSample, setLoadingSample] = useState(false);

  const load = async () => {
    setLoading(true);
    setErrorMsg('');
    try {
      const [ov, sk, ins] = await Promise.all([
        api.request('/analytics/overview'),
        api.request('/analytics/cashflow-sankey'),
        api.request('/ai/insights'),
      ]);
      setOverview(ov);
      setSankey(sk);
      setInsights(ins.insights || []);
    } catch (err: any) {
      setErrorMsg(err?.message || 'Unable to connect to financial API.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [refreshTick]);

  const handleLoadSample = async () => {
    setLoadingSample(true);
    setErrorMsg('');
    try {
      await api.request('/transactions/load-sample', { method: 'POST' });
      onDataChanged();
      await load();
    } catch (err: any) {
      setErrorMsg(err?.message || 'Could not load sample ledger.');
    } finally {
      setLoadingSample(false);
    }
  };

  if (loading && !overview) {
    return (
      <div className="grid grid-cols-1 md:grid-cols-4 gap-5 animate-pulse">
        {[...Array(4)].map((_, i) => (
          <div key={i} className="wealth-card h-36 bg-slate-200/60 dark:bg-white/[0.03]" />
        ))}
      </div>
    );
  }

  const summary = overview?.summary || { total_spending: 0, total_income: 0, net_flow: 0, savings_rate: 0, transaction_count: 0 };
  const health = overview?.health_score || { overall_score: 0, grade: 'N/A', component_scores: {} };
  const categories = overview?.categories || [];
  const monthly = overview?.monthly_trends || [];
  const rails = overview?.payment_rails || [];
  const comparison = overview?.period_comparison || {};

  const spendingDelta = Number(comparison.spending_change_pct || 0);
  const incomeDelta = Number(comparison.income_change_pct || 0);
  const displayName = user.full_name?.split(' ')[0] || user.username;
  const periodLabel = monthly.length > 0
    ? `${monthly[0].month} – ${monthly[monthly.length - 1].month}`
    : 'All Time';

  const top3Cats = categories.slice(0, 3);
  const maxCatAmt = Math.max(...top3Cats.map((c: any) => Number(c.total_amount || 0)), 1);
  const avgMonthlyIncome = monthly.length > 0
    ? monthly.reduce((acc: number, m: any) => acc + Number(m.total_income || 0), 0) / monthly.length
    : summary.total_income;
  const avgMonthlySpend = monthly.length > 0
    ? monthly.reduce((acc: number, m: any) => acc + Number(m.total_spending || 0), 0) / monthly.length
    : summary.total_spending;

  const peakMonthIdx = monthly.reduce(
    (best: number, m: any, i: number, arr: any[]) =>
      Number(m.total_income || 0) >= Number(arr[best]?.total_income || 0) ? i : best,
    Math.max(0, monthly.length - 1),
  );

  return (
    <div className="space-y-6">
      {/* Empty Onboarding Banner */}
      {summary.transaction_count === 0 && (
        <div className="wealth-card p-6 border-indigo-500/30 bg-gradient-to-r from-indigo-500/10 via-emerald-500/5 to-transparent flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
          <div>
            <h3 className="text-lg font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <Database className="w-5 h-5 text-emerald-500" />
              Get Started with Your Personal Ledger
            </h3>
            <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
              Import a bank CSV/Excel statement, type an expense in the quick bar above, or load a sample 4-month ledger to explore every dashboard view.
            </p>
          </div>
          <div className="flex gap-3 shrink-0">
            <button onClick={() => onNavigate('transactions')} className="wealth-btn-secondary">
              Import Statement
            </button>
            <button onClick={handleLoadSample} disabled={loadingSample} className="wealth-btn-primary">
              {loadingSample ? 'Loading...' : 'Load Sample Data'}
            </button>
          </div>
        </div>
      )}

      {/* Executive Greeting & Controls */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-[26px] font-bold tracking-tight text-slate-900 dark:text-white">
            Hello, {displayName}!
          </h1>
          <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-0.5">
            Track your cash flow, category spending, and savings performance in real time.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="inline-flex items-center gap-2 rounded-full border border-slate-200 dark:border-white/[0.08] bg-white dark:bg-[#15161B] px-3.5 py-2 text-xs font-medium text-slate-700 dark:text-slate-300">
            <Calendar className="w-3.5 h-3.5 text-slate-400" />
            <span>{periodLabel}</span>
          </div>
          <button
            onClick={() => api.downloadBlob('/transactions/export/csv', 'transactions_export.csv')}
            className="wealth-btn-secondary rounded-full py-2 px-3.5 text-xs"
          >
            <Download className="w-3.5 h-3.5" /> Export
          </button>
        </div>
      </div>

      {errorMsg && (
        <div className="wealth-card p-4 border-rose-500/30 bg-rose-500/10 text-xs font-medium text-rose-700 dark:text-rose-300">
          {errorMsg}
        </div>
      )}

      {/* Main Bento Grid: Left Financial Health & Cashflow Summary (4) + Right KPIs & Cashflow Chart (8) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Left Column */}
        <div className="lg:col-span-4 flex flex-col gap-5">
          {/* Financial Health & Net Pulse Card */}
          <div className="wealth-card p-6 flex-1 flex flex-col justify-between gap-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-xs font-semibold text-slate-600 dark:text-slate-300">
                <span className="w-7 h-7 rounded-full bg-slate-100 dark:bg-white/[0.06] flex items-center justify-center">
                  <HeartPulse className="w-3.5 h-3.5 text-emerald-500" />
                </span>
                Financial Health
              </div>
              <button
                onClick={() => onNavigate('wealth')}
                className="text-xs font-semibold text-indigo-600 dark:text-indigo-400 hover:underline flex items-center gap-0.5"
              >
                Goals & Accounts <ArrowUpRight className="w-3.5 h-3.5" />
              </button>
            </div>

            <div className="flex items-end justify-between gap-3">
              <div>
                <div className="flex items-baseline gap-2.5">
                  <span className="text-3xl font-bold font-mono tabular-nums text-slate-900 dark:text-white">
                    {Math.round(health.overall_score)}
                    <span className="text-base font-medium text-slate-400">/100</span>
                  </span>
                  <span className="px-2 py-0.5 rounded-full text-[11px] font-bold bg-emerald-500/15 text-emerald-700 dark:text-emerald-400">
                    Grade {health.grade}
                  </span>
                </div>
                <div className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                  Avg monthly spend: <span className="font-mono font-semibold text-slate-700 dark:text-slate-200">{formatMoney(avgMonthlySpend, currency)}</span>
                </div>
              </div>
              {monthly.length > 1 && (
                <div className="w-24 h-12">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={monthly}>
                      <Area type="monotone" dataKey="total_income" stroke="#22D38B" strokeWidth={2} fill="#22D38B" fillOpacity={0.15} />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>

            <div className="grid grid-cols-3 gap-2 pt-3 border-t border-slate-200/80 dark:border-white/[0.06]">
              {[
                { label: 'Savings', val: health.component_scores?.savings_rate ?? 0 },
                { label: 'Stability', val: health.component_scores?.spending_volatility ?? 0 },
                { label: 'Budgets', val: health.component_scores?.budget_adherence ?? 0 },
              ].map((m) => (
                <div key={m.label} className="rounded-xl bg-slate-100/80 dark:bg-[#1B1D24] px-2.5 py-2">
                  <div className="text-[10px] text-slate-500 dark:text-slate-400">{m.label}</div>
                  <div className="text-xs font-bold font-mono text-slate-900 dark:text-white mt-0.5">
                    {Math.round(m.val)}%
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Essentials vs Discretionary & Period Allocation Card */}
          <div className="wealth-card p-6 flex flex-col justify-between gap-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-xs font-semibold text-slate-600 dark:text-slate-300">
                <span className="w-7 h-7 rounded-full bg-indigo-500/12 flex items-center justify-center">
                  <Layers className="w-3.5 h-3.5 text-indigo-500" />
                </span>
                Spending Balance
              </div>
              <button
                onClick={() => onNavigate('budgets')}
                className="text-xs font-semibold text-indigo-600 dark:text-indigo-400 hover:underline flex items-center gap-0.5"
              >
                Manage Budgets <ArrowUpRight className="w-3.5 h-3.5" />
              </button>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div className="p-3.5 rounded-2xl bg-slate-100/80 dark:bg-[#1B1D24] border border-slate-200 dark:border-white/[0.05]">
                <div className="text-[11px] text-slate-500 dark:text-slate-400">Essentials</div>
                <div className="text-sm font-bold font-mono text-slate-900 dark:text-white mt-1 tabular-nums">
                  {formatCompactMoney(sankey?.needs_total || 0, currency)}
                </div>
              </div>
              <div className="p-3.5 rounded-2xl bg-slate-100/80 dark:bg-[#1B1D24] border border-slate-200 dark:border-white/[0.05]">
                <div className="text-[11px] text-slate-500 dark:text-slate-400">Discretionary</div>
                <div className="text-sm font-bold font-mono text-indigo-600 dark:text-indigo-400 mt-1 tabular-nums">
                  {formatCompactMoney(sankey?.wants_total || 0, currency)}
                </div>
              </div>
            </div>

            <div className="pt-3 border-t border-slate-200/80 dark:border-white/[0.06] flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
              <span className="inline-flex items-center gap-1.5">
                <ShieldCheck className="w-3.5 h-3.5 text-emerald-500" />
                Active protection enabled
              </span>
              <button
                onClick={() => onNavigate('anomalies')}
                className="font-semibold text-slate-700 dark:text-slate-200 hover:underline"
              >
                View Alerts
              </button>
            </div>
          </div>
        </div>

        {/* Right Column */}
        <div className="lg:col-span-8 flex flex-col gap-5">
          {/* 3 Detailed KPI Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-5">
            <div className="wealth-card-hover p-5">
              <div className="flex items-center gap-2 text-xs font-medium text-slate-500 dark:text-slate-400">
                <span className="w-6 h-6 rounded-full bg-slate-100 dark:bg-white/[0.06] flex items-center justify-center">
                  <TrendingUp className="w-3.5 h-3.5 text-emerald-500" />
                </span>
                Total Income
              </div>
              <div className="mt-3 flex items-baseline justify-between gap-2">
                <span className="text-2xl font-bold font-mono tabular-nums text-slate-900 dark:text-white">
                  {formatCompactMoney(summary.total_income, currency)}
                </span>
                <span className={`px-2 py-0.5 rounded-full text-[11px] font-bold ${
                  incomeDelta >= 0
                    ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-400'
                    : 'bg-rose-500/15 text-rose-700 dark:text-rose-400'
                }`}>
                  {incomeDelta >= 0 ? '+' : ''}{incomeDelta.toFixed(1)}%
                </span>
              </div>
              <div className="mt-2 text-xs text-slate-500 dark:text-slate-400">
                Avg {formatMoney(avgMonthlyIncome, currency)} / month
              </div>
            </div>

            <div className="wealth-card-hover p-5">
              <div className="flex items-center gap-2 text-xs font-medium text-slate-500 dark:text-slate-400">
                <span className="w-6 h-6 rounded-full bg-slate-100 dark:bg-white/[0.06] flex items-center justify-center">
                  <Wallet className="w-3.5 h-3.5 text-indigo-500" />
                </span>
                Net Savings
              </div>
              <div className="mt-3 flex items-baseline justify-between gap-2">
                <span className={`text-2xl font-bold font-mono tabular-nums ${
                  summary.net_flow >= 0 ? 'text-slate-900 dark:text-white' : 'text-rose-600 dark:text-rose-400'
                }`}>
                  {formatCompactMoney(summary.net_flow, currency)}
                </span>
                <span className={`px-2 py-0.5 rounded-full text-[11px] font-bold ${
                  summary.savings_rate >= 0
                    ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-400'
                    : 'bg-rose-500/15 text-rose-700 dark:text-rose-400'
                }`}>
                  {summary.savings_rate.toFixed(1)}% rate
                </span>
              </div>
              <div className="mt-2 text-xs text-slate-500 dark:text-slate-400">
                {formatMoney(summary.net_flow, currency)} retained
              </div>
            </div>

            <div className="wealth-card-hover p-5">
              <div className="flex items-center gap-2 text-xs font-medium text-slate-500 dark:text-slate-400">
                <span className="w-6 h-6 rounded-full bg-slate-100 dark:bg-white/[0.06] flex items-center justify-center">
                  <TrendingDown className="w-3.5 h-3.5 text-rose-500" />
                </span>
                Total Expenses
              </div>
              <div className="mt-3 flex items-baseline justify-between gap-2">
                <span className="text-2xl font-bold font-mono tabular-nums text-slate-900 dark:text-white">
                  {formatCompactMoney(summary.total_spending, currency)}
                </span>
                <span className={`px-2 py-0.5 rounded-full text-[11px] font-bold ${
                  spendingDelta <= 0
                    ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-400'
                    : 'bg-rose-500/15 text-rose-700 dark:text-rose-400'
                }`}>
                  {spendingDelta >= 0 ? '+' : ''}{spendingDelta.toFixed(1)}%
                </span>
              </div>
              <div className="mt-2 text-xs text-slate-500 dark:text-slate-400">
                {summary.transaction_count} transactions recorded
              </div>
            </div>
          </div>

          {/* Cash Flow Dual Area Chart */}
          <div className="wealth-card p-6 flex-1">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-5">
              <div>
                <h3 className="text-base font-bold text-slate-900 dark:text-white">Cash Flow Impact</h3>
                <p className="text-xs text-slate-500 dark:text-slate-400">Monthly income vs expenses across statements</p>
              </div>
              <div className="flex items-center gap-4 text-xs font-medium text-slate-600 dark:text-slate-300">
                <span className="flex items-center gap-1.5">
                  <span className="w-2.5 h-2.5 rounded-full bg-[#4ADE80]" /> Income
                </span>
                <span className="flex items-center gap-1.5">
                  <span className="w-2.5 h-2.5 rounded-full bg-[#818CF8]" /> Expenses
                </span>
              </div>
            </div>

            {monthly.length > 0 ? (
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={monthly}>
                    <defs>
                      <linearGradient id="incomeGlow" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="#4ADE80" stopOpacity={0.22} />
                        <stop offset="100%" stopColor="#4ADE80" stopOpacity={0.0} />
                      </linearGradient>
                      <pattern id="diagonalHatch" width="8" height="8" patternTransform="rotate(45 0 0)" patternUnits="userSpaceOnUse">
                        <rect width="8" height="8" fill="rgba(99, 102, 241, 0.12)" />
                        <line x1="0" y1="0" x2="0" y2="8" stroke="rgba(129, 140, 248, 0.35)" strokeWidth="2" />
                      </pattern>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" vertical={false} />
                    <XAxis dataKey="month" stroke="#64748B" fontSize={12} tickLine={false} axisLine={false} />
                    <YAxis stroke="#64748B" fontSize={12} tickLine={false} axisLine={false} />
                    <Tooltip content={<ChartTooltip currency={currency} />} />
                    <Area
                      type="monotone"
                      dataKey="total_income"
                      name="Income"
                      stroke="#4ADE80"
                      strokeWidth={2.5}
                      fill="url(#incomeGlow)"
                      dot={{ r: 3, fill: '#4ADE80' }}
                    />
                    <Area
                      type="monotone"
                      dataKey="total_spending"
                      name="Expenses"
                      stroke="#818CF8"
                      strokeWidth={2.5}
                      fill="url(#diagonalHatch)"
                      dot={{ r: 3, fill: '#818CF8' }}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <div className="h-64 flex items-center justify-center text-sm text-slate-500">
                Import transactions to visualize your monthly cash flow curve.
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Bottom Bento Row: Expense Breakdown (5) + Monthly Income Pill Bars (4) + Category Share & Rails (3) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Expense Breakdown with Dotted Stem Leaders & Proportional Pills */}
        <div className="wealth-card p-6 lg:col-span-5 flex flex-col justify-between">
          <div className="flex items-center justify-between mb-6">
            <div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white">Expense Breakdown</h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">Top 3 spending categories</p>
            </div>
            <button onClick={() => onNavigate('analytics')} className="text-xs font-semibold text-indigo-600 dark:text-indigo-400 hover:underline">
              Full View
            </button>
          </div>

          {top3Cats.length > 0 ? (
            <div className="space-y-5">
              <div className="grid grid-cols-3 gap-3 items-end">
                {top3Cats.map((c: any, idx: number) => {
                  const pct = Math.max(22, Math.round((Number(c.total_amount) / maxCatAmt) * 100));
                  const barTone =
                    idx === 0
                      ? 'bg-gradient-to-r from-[#6366F1] to-[#818CF8] shadow-sm shadow-indigo-500/30'
                      : idx === 1
                      ? 'bg-gradient-to-r from-[#22D38B] to-[#10B981] shadow-sm shadow-emerald-500/25'
                      : 'bg-gradient-to-r from-[#F59E0B] to-[#F97316] shadow-sm shadow-amber-500/25';
                  return (
                    <div key={c.category} className="space-y-2">
                      <div className="flex items-baseline justify-between gap-1">
                        <span className="text-xs font-mono font-bold text-slate-900 dark:text-white">
                          {formatCompactMoney(c.total_amount, currency)}
                        </span>
                        <span className="text-[10px] font-mono text-slate-500 dark:text-slate-400">
                          {c.percentage}%
                        </span>
                      </div>
                      <div className="h-9 border-l border-dashed border-slate-300 dark:border-white/20 ml-1" />
                      <div className="h-9 rounded-xl bg-slate-200/75 dark:bg-white/[0.06] p-1 flex items-center">
                        <div className={`h-full rounded-lg transition-all ${barTone}`} style={{ width: `${pct}%` }} />
                      </div>
                      <div className="text-xs font-medium text-slate-700 dark:text-slate-300 truncate">
                        {c.category}
                      </div>
                    </div>
                  );
                })}
              </div>

              {sankey && (
                <div className="pt-3 border-t border-slate-200/80 dark:border-white/[0.06] flex flex-wrap justify-between gap-2 text-xs text-slate-500 dark:text-slate-400">
                  <span>Essentials: <strong className="font-mono text-slate-900 dark:text-white">{formatMoney(sankey.needs_total, currency)}</strong></span>
                  <span>Discretionary: <strong className="font-mono text-slate-900 dark:text-white">{formatMoney(sankey.wants_total, currency)}</strong></span>
                </div>
              )}
            </div>
          ) : (
            <div className="py-12 text-center text-sm text-slate-500">No expense categories recorded yet.</div>
          )}
        </div>

        {/* Monthly Income / Savings Pill Bar Chart */}
        <div className="wealth-card p-6 lg:col-span-4 flex flex-col justify-between">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white">Monthly Income</h3>
              <div className="flex items-center gap-2 mt-1">
                <span className="text-xl font-bold font-mono text-slate-900 dark:text-white">
                  {formatCompactMoney(avgMonthlyIncome, currency)}
                </span>
                <span className="text-[11px] font-bold px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-700 dark:text-emerald-400">
                  avg / mo
                </span>
              </div>
            </div>
          </div>

          {monthly.length > 0 ? (
            <div className="h-44 mt-2">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={monthly} margin={{ top: 20, right: 6, left: 6, bottom: 0 }}>
                  <defs>
                    <linearGradient id="incomePillNormal" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#22D38B" stopOpacity={0.9} />
                      <stop offset="100%" stopColor="#10B981" stopOpacity={0.45} />
                    </linearGradient>
                    <linearGradient id="incomePillPeak" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#818CF8" stopOpacity={1} />
                      <stop offset="100%" stopColor="#6366F1" stopOpacity={0.7} />
                    </linearGradient>
                  </defs>
                  <XAxis dataKey="month" stroke="#64748B" fontSize={11} tickLine={false} axisLine={false} />
                  <YAxis hide domain={[0, (dataMax: number) => Math.max(dataMax * 1.18, 1)]} />
                  <Tooltip content={<ChartTooltip currency={currency} />} cursor={{ fill: 'rgba(148,163,184,0.08)' }} />
                  <Bar dataKey="total_income" name="Monthly Income" radius={[10, 10, 10, 10]} maxBarSize={44}>
                    {monthly.map((m: any, i: number) => (
                      <Cell
                        key={i}
                        fill={
                          Number(m.total_income || 0) <= 0
                            ? 'rgba(148, 163, 184, 0.2)'
                            : i === peakMonthIdx
                            ? 'url(#incomePillPeak)'
                            : 'url(#incomePillNormal)'
                        }
                      />
                    ))}
                    <LabelList
                      dataKey="total_income"
                      position="top"
                      formatter={(v: any) => formatCompactMoney(Number(v || 0), currency)}
                      style={{ fill: '#94A3B8', fontSize: 10, fontFamily: 'monospace', fontWeight: 600 }}
                    />
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="h-44 flex items-center justify-center text-sm text-slate-500">No monthly income data.</div>
          )}
        </div>

        {/* Category Distribution Donut & Payment Rails */}
        <div className="wealth-card p-6 lg:col-span-3 flex flex-col justify-between">
          <div>
            <h3 className="text-base font-bold text-slate-900 dark:text-white">Category Share</h3>
            <p className="text-xs text-slate-500 dark:text-slate-400">Spending mix & payment methods</p>
          </div>
          {categories.length > 0 ? (
            <>
              <div className="h-36 my-2">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={categories.slice(0, 6)}
                      dataKey="total_amount"
                      nameKey="category"
                      innerRadius={38}
                      outerRadius={58}
                      paddingAngle={3}
                    >
                      {categories.slice(0, 6).map((_: any, i: number) => (
                        <Cell key={i} fill={CHART_COLORS[i % CHART_COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip content={<ChartTooltip currency={currency} />} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div className="space-y-1.5">
                {categories.slice(0, 3).map((c: any, i: number) => (
                  <div key={c.category} className="flex items-center justify-between text-xs">
                    <span className="flex items-center gap-2 text-slate-700 dark:text-slate-300 truncate">
                      <span className="w-2 h-2 rounded-full shrink-0" style={{ backgroundColor: CHART_COLORS[i % CHART_COLORS.length] }} />
                      {c.category}
                    </span>
                    <span className="font-mono font-semibold text-slate-900 dark:text-white">{c.percentage}%</span>
                  </div>
                ))}
                {rails.length > 0 && (
                  <div className="pt-2 border-t border-slate-200/80 dark:border-white/[0.06] flex flex-wrap gap-1.5">
                    {rails.slice(0, 3).map((r: any) => (
                      <span key={r.rail} className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-slate-100 dark:bg-[#1B1D24] text-slate-700 dark:text-slate-300">
                        {r.rail} {r.percentage}%
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </>
          ) : (
            <div className="py-12 text-center text-sm text-slate-500">No data yet.</div>
          )}
        </div>
      </div>

      {/* Proactive Financial Insights */}
      {insights.length > 0 && (
        <div className="wealth-card p-6">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-indigo-500" /> Recommended Financial Actions
            </h3>
            <button onClick={() => onNavigate('analytics')} className="text-xs font-semibold text-indigo-600 dark:text-indigo-400 hover:underline">
              Explore Cashflow & Habits →
            </button>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3.5">
            {insights.slice(0, 4).map((ins, i) => (
              <div key={i} className="p-4 rounded-2xl bg-slate-100/80 dark:bg-[#1B1D24] border border-slate-200 dark:border-white/[0.06] space-y-1.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-bold text-slate-900 dark:text-white line-clamp-1">{ins.title}</span>
                  <span className={`text-[10px] uppercase font-bold px-2 py-0.5 rounded-full shrink-0 ${
                    ins.priority === 'high'
                      ? 'bg-rose-500/15 text-rose-700 dark:text-rose-400'
                      : ins.priority === 'medium'
                      ? 'bg-amber-500/15 text-amber-700 dark:text-amber-400'
                      : 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-400'
                  }`}>
                    {ins.priority}
                  </span>
                </div>
                <p className="text-xs text-slate-600 dark:text-slate-400 leading-relaxed line-clamp-2">{ins.description}</p>
                {ins.potential_savings > 0 && (
                  <div className="text-[11px] font-mono font-semibold text-emerald-600 dark:text-emerald-400 pt-1">
                    Save ~{formatMoney(ins.potential_savings, currency)}/mo
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
