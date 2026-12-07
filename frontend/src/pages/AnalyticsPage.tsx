import React, { useEffect, useState } from 'react';
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  BarChart,
  Bar,
  Cell,
  LabelList,
} from 'recharts';
import {
  TrendingUp,
  TrendingDown,
  Minus,
  Compass,
  Calendar,
  Store,
  CheckCircle2,
  ArrowUpRight,
} from 'lucide-react';
import { api } from '../lib/api';
import { formatMoney, formatCompactMoney } from '../lib/format';
import { ChartTooltip } from '../components/ChartTooltip';

interface AnalyticsPageProps {
  currency: string;
  refreshTick: number;
}

export const AnalyticsPage: React.FC<AnalyticsPageProps> = ({ currency, refreshTick }) => {
  const [forecast, setForecast] = useState<any>(null);
  const [behavior, setBehavior] = useState<any>(null);
  const [dailyPattern, setDailyPattern] = useState<any>(null);
  const [merchants, setMerchants] = useState<any[]>([]);
  const [topExpenses, setTopExpenses] = useState<any[]>([]);
  const [errorMsg, setErrorMsg] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    setErrorMsg('');
    Promise.all([
      api.request<any>('/analytics/forecast?days=30'),
      api.request<any>('/analytics/behavior-profile'),
      api.request<any>('/analytics/daily-pattern'),
      api.request<{ merchants: any[] }>('/analytics/merchants'),
      api.request<{ top_expenses: any[] }>('/analytics/top-expenses?limit=6'),
    ])
      .then(([fc, bh, dp, mc, te]) => {
        setForecast(fc?.summary || null);
        setBehavior(bh || null);
        setDailyPattern(dp || null);
        setMerchants(mc?.merchants || []);
        setTopExpenses(te?.top_expenses || []);
      })
      .catch((err: any) => setErrorMsg(err?.message || 'Unable to load analytics right now.'))
      .finally(() => setLoading(false));
  }, [refreshTick]);

  const dowData = dailyPattern?.pattern
    ? ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'].map((day) => ({
        day: day.slice(0, 3),
        fullDay: day,
        average: dailyPattern.pattern[day]?.average || 0,
        total: dailyPattern.pattern[day]?.total || 0,
        count: dailyPattern.pattern[day]?.count || 0,
      }))
    : [];

  const totalMerchantSpend = merchants.reduce((acc, m) => acc + (m.total_spent || 0), 0);
  const features = behavior?.features || {};

  if (loading) {
    return (
      <div className="space-y-5 animate-pulse">
        <div className="h-14 wealth-card" />
        <div className="grid lg:grid-cols-3 gap-5">
          <div className="h-72 wealth-card" />
          <div className="lg:col-span-2 h-72 wealth-card" />
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Page Header */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white tracking-tight">
            Cashflow & Spending Habits
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
            30-day expense outlook, personalized spending profile, weekday patterns, and top merchants
          </p>
        </div>
        {forecast?.forecast_available && (
          <div className="flex items-center gap-2 px-3.5 py-2 rounded-full bg-white dark:bg-[#15161B] border border-slate-200 dark:border-white/[0.07] text-xs font-medium text-slate-600 dark:text-slate-300">
            <span>Daily Projected Avg:</span>
            <span className="font-bold text-slate-900 dark:text-white tabular-nums">
              {formatMoney(forecast.average_daily || 0, currency)}
            </span>
          </div>
        )}
      </div>

      {errorMsg && (
        <div className="wealth-card p-4 border-rose-500/30 bg-rose-500/10 text-xs font-medium text-rose-700 dark:text-rose-300">
          {errorMsg}
        </div>
      )}

      {/* Top Grid: Spending Profile + 30-Day Expense Outlook */}
      <div className="grid lg:grid-cols-12 gap-5">
        {/* Spending Profile Card */}
        <div className="lg:col-span-5 wealth-card p-6 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-4">
              <span className="inline-flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
                <Compass className="w-3.5 h-3.5" /> Spending Profile
              </span>
              {behavior?.available && (
                <span className="text-[11px] font-semibold px-2.5 py-1 rounded-full bg-emerald-500/10 text-emerald-700 dark:text-emerald-400">
                  Live Pattern
                </span>
              )}
            </div>

            {behavior?.available ? (
              <>
                <h2 className="text-2xl font-bold text-slate-900 dark:text-white tracking-tight">
                  {behavior.profile_name}
                </h2>
                <p className="text-sm text-slate-600 dark:text-slate-400 mt-2 leading-relaxed">
                  {behavior.description}
                </p>

                {/* Behavioral Ratios Grid */}
                <div className="grid grid-cols-2 gap-2.5 mt-5">
                  <div className="p-3 rounded-2xl bg-slate-100/80 dark:bg-[#1B1D24] border border-slate-200 dark:border-white/[0.05]">
                    <div className="text-[11px] text-slate-500 dark:text-slate-400">Net Savings Rate</div>
                    <div className="text-base font-bold text-slate-900 dark:text-white tabular-nums mt-0.5">
                      {((features.savings_rate || 0) * 100).toFixed(1)}%
                    </div>
                  </div>
                  <div className="p-3 rounded-2xl bg-slate-100/80 dark:bg-[#1B1D24] border border-slate-200 dark:border-white/[0.05]">
                    <div className="text-[11px] text-slate-500 dark:text-slate-400">Weekend Share</div>
                    <div className="text-base font-bold text-slate-900 dark:text-white tabular-nums mt-0.5">
                      {((features.weekend_spending_ratio || 0) * 100).toFixed(1)}%
                    </div>
                  </div>
                  <div className="p-3 rounded-2xl bg-slate-100/80 dark:bg-[#1B1D24] border border-slate-200 dark:border-white/[0.05]">
                    <div className="text-[11px] text-slate-500 dark:text-slate-400">Fixed & Recurring</div>
                    <div className="text-base font-bold text-slate-900 dark:text-white tabular-nums mt-0.5">
                      {((features.subscription_ratio || 0) * 100).toFixed(1)}%
                    </div>
                  </div>
                  <div className="p-3 rounded-2xl bg-slate-100/80 dark:bg-[#1B1D24] border border-slate-200 dark:border-white/[0.05]">
                    <div className="text-[11px] text-slate-500 dark:text-slate-400">Categories Used</div>
                    <div className="text-base font-bold text-slate-900 dark:text-white tabular-nums mt-0.5">
                      {Math.round(features.category_diversity || 0)}
                    </div>
                  </div>
                </div>

                {/* Action Steps */}
                <div className="mt-5 pt-4 border-t border-slate-200 dark:border-white/[0.06] space-y-2">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    Recommended Focus
                  </div>
                  {(behavior.recommendations || []).slice(0, 3).map((rec: string, i: number) => (
                    <div key={i} className="flex items-start gap-2 text-xs text-slate-700 dark:text-slate-300">
                      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500 shrink-0 mt-0.5" />
                      <span>{rec}</span>
                    </div>
                  ))}
                </div>
              </>
            ) : (
              <p className="text-sm text-slate-500 dark:text-slate-400 py-8">
                {behavior?.message || 'Add transactions to unlock your spending profile.'}
              </p>
            )}
          </div>
        </div>

        {/* 30-Day Expense Outlook Card */}
        <div className="lg:col-span-7 wealth-card p-6 flex flex-col justify-between">
          <div className="flex flex-wrap items-start justify-between gap-3 mb-4">
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                30-Day Expense Outlook
              </div>
              <div className="flex items-baseline gap-3 mt-1">
                <span className="text-3xl font-bold text-slate-900 dark:text-white tabular-nums">
                  {forecast?.forecast_available ? formatMoney(forecast.total_predicted, currency) : formatMoney(0, currency)}
                </span>
                {forecast?.forecast_available && (
                  <span className="text-xs text-slate-500 dark:text-slate-400">projected over next 30 days</span>
                )}
              </div>
            </div>

            {forecast?.forecast_available && (
              <div className="flex items-center gap-2">
                <span
                  className={`inline-flex items-center gap-1 px-3 py-1 rounded-full text-xs font-semibold ${
                    forecast.trend === 'increasing'
                      ? 'bg-rose-500/12 text-rose-600 dark:text-rose-400'
                      : forecast.trend === 'decreasing'
                        ? 'bg-emerald-500/12 text-emerald-600 dark:text-emerald-400'
                        : 'bg-slate-200/70 dark:bg-white/[0.08] text-slate-700 dark:text-slate-300'
                  }`}
                >
                  {forecast.trend === 'increasing' ? (
                    <TrendingUp className="w-3.5 h-3.5" />
                  ) : forecast.trend === 'decreasing' ? (
                    <TrendingDown className="w-3.5 h-3.5" />
                  ) : (
                    <Minus className="w-3.5 h-3.5" />
                  )}
                  {forecast.trend_pct > 0 ? `+${forecast.trend_pct}%` : `${forecast.trend_pct}%`} pace
                </span>
              </div>
            )}
          </div>

          {forecast?.forecast_available && forecast.daily_series?.length > 0 ? (
            <>
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={forecast.daily_series} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                    <defs>
                      <linearGradient id="outlookGrad" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="#6366F1" stopOpacity={0.35} />
                        <stop offset="100%" stopColor="#6366F1" stopOpacity={0.02} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" vertical={false} />
                    <XAxis
                      dataKey="date"
                      tick={{ fontSize: 11, fill: '#94A3B8' }}
                      tickFormatter={(v) => String(v).slice(5)}
                      axisLine={false}
                      tickLine={false}
                    />
                    <YAxis
                      tick={{ fontSize: 11, fill: '#94A3B8' }}
                      tickFormatter={(v) => formatCompactMoney(Number(v), currency)}
                      axisLine={false}
                      tickLine={false}
                      width={62}
                    />
                    <Tooltip content={<ChartTooltip currency={currency} />} />
                    <Area
                      type="monotone"
                      dataKey="upper"
                      name="Upper Range"
                      stroke="transparent"
                      fill="#6366F1"
                      fillOpacity={0.08}
                    />
                    <Area
                      type="monotone"
                      dataKey="predicted"
                      name="Projected Daily Spend"
                      stroke="#4ADE80"
                      strokeWidth={2.5}
                      fill="url(#outlookGrad)"
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
              <div className="grid grid-cols-3 gap-3 mt-4 pt-4 border-t border-slate-200 dark:border-white/[0.06] text-xs">
                <div>
                  <span className="text-slate-400">Daily Average</span>
                  <div className="font-semibold text-slate-900 dark:text-white tabular-nums mt-0.5">
                    {formatMoney(forecast.average_daily || 0, currency)}
                  </div>
                </div>
                <div>
                  <span className="text-slate-400">Lowest Expected Day</span>
                  <div className="font-semibold text-slate-900 dark:text-white tabular-nums mt-0.5">
                    {formatMoney(forecast.min_daily || 0, currency)}
                  </div>
                </div>
                <div>
                  <span className="text-slate-400">Peak Expected Day</span>
                  <div className="font-semibold text-slate-900 dark:text-white tabular-nums mt-0.5">
                    {formatMoney(forecast.max_daily || 0, currency)}
                  </div>
                </div>
              </div>
            </>
          ) : (
            <div className="h-60 flex items-center justify-center text-sm text-slate-500 dark:text-slate-400">
              {forecast?.message || 'Add at least 3 days of expenses to view your 30-day cashflow outlook.'}
            </div>
          )}
        </div>
      </div>

      {/* Bottom Grid: Weekly Spending Pattern + Top Merchants + Largest Purchases */}
      <div className="grid lg:grid-cols-12 gap-5">
        {/* Weekly Spending Pattern */}
        <div className="lg:col-span-6 wealth-card p-6">
          <div className="flex items-start justify-between gap-3 mb-5">
            <div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
                <Calendar className="w-4 h-4 text-indigo-500 dark:text-indigo-400" />
                Weekly Spending Pattern
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                Average transaction size across all recorded weekdays
              </p>
            </div>
            {dailyPattern?.highest_spending_day && (
              <span className="text-xs font-semibold px-3 py-1 rounded-full bg-indigo-500/12 text-indigo-600 dark:text-indigo-400">
                Peak: {dailyPattern.highest_spending_day}
              </span>
            )}
          </div>

          {dowData.some((d) => d.average > 0) ? (
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={dowData} margin={{ top: 20, right: 8, left: 0, bottom: 0 }}>
                  <defs>
                    <linearGradient id="dowNormalGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#22D38B" stopOpacity={0.92} />
                      <stop offset="100%" stopColor="#10B981" stopOpacity={0.5} />
                    </linearGradient>
                    <linearGradient id="dowPeakGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#818CF8" stopOpacity={1} />
                      <stop offset="100%" stopColor="#6366F1" stopOpacity={0.75} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" vertical={false} />
                  <XAxis dataKey="day" tick={{ fontSize: 11, fill: '#94A3B8' }} axisLine={false} tickLine={false} />
                  <YAxis
                    tick={{ fontSize: 11, fill: '#94A3B8' }}
                    tickFormatter={(v) => formatCompactMoney(Number(v), currency)}
                    domain={[0, (dataMax: number) => Math.max(dataMax * 1.18, 1)]}
                    axisLine={false}
                    tickLine={false}
                    width={58}
                  />
                  <Tooltip content={<ChartTooltip currency={currency} />} cursor={{ fill: 'rgba(148,163,184,0.08)' }} />
                  <Bar dataKey="average" name="Avg Transaction" radius={[10, 10, 4, 4]} maxBarSize={44}>
                    {dowData.map((entry, idx) => (
                      <Cell
                        key={idx}
                        fill={
                          entry.average <= 0
                            ? 'rgba(148, 163, 184, 0.2)'
                            : entry.fullDay === dailyPattern?.highest_spending_day
                              ? 'url(#dowPeakGrad)'
                              : 'url(#dowNormalGrad)'
                        }
                      />
                    ))}
                    <LabelList
                      dataKey="average"
                      position="top"
                      formatter={(v: any) => (Number(v || 0) > 0 ? formatCompactMoney(Number(v), currency) : '')}
                      style={{ fill: '#94A3B8', fontSize: 10, fontFamily: 'monospace', fontWeight: 600 }}
                    />
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="h-56 flex items-center justify-center text-sm text-slate-500 dark:text-slate-400">
              No weekday spending records available yet.
            </div>
          )}
        </div>

        {/* Top Merchants */}
        <div className="lg:col-span-6 wealth-card p-6">
          <div className="flex items-start justify-between gap-3 mb-4">
            <div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
                <Store className="w-4 h-4 text-emerald-500" />
                Top Merchants
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                Highest cumulative spend across your recorded accounts
              </p>
            </div>
            <span className="text-xs font-medium text-slate-500 dark:text-slate-400">
              {merchants.length} active merchants
            </span>
          </div>

          <div className="space-y-2.5 max-h-60 overflow-y-auto pr-1">
            {merchants.length === 0 ? (
              <p className="text-sm text-slate-500 dark:text-slate-400 py-8 text-center">
                No merchant spend recorded yet.
              </p>
            ) : (
              merchants.slice(0, 6).map((m, idx) => {
                const share = totalMerchantSpend > 0 ? ((m.total_spent || 0) / totalMerchantSpend) * 100 : 0;
                return (
                  <div
                    key={idx}
                    className="p-3.5 rounded-2xl bg-slate-100/80 dark:bg-[#1B1D24] border border-slate-200 dark:border-white/[0.05] flex items-center justify-between gap-3"
                  >
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-sm font-semibold text-slate-900 dark:text-white truncate">
                          {m.merchant || 'General Merchant'}
                        </span>
                        <span className="text-sm font-bold text-slate-900 dark:text-white tabular-nums shrink-0">
                          {formatMoney(m.total_spent || 0, currency)}
                        </span>
                      </div>
                      <div className="flex items-center justify-between gap-2 mt-1.5">
                        <span className="text-[11px] text-slate-500 dark:text-slate-400">
                          {m.category || 'Other'} • {m.transaction_count || 0} transactions
                        </span>
                        <span className="text-[11px] font-medium text-indigo-600 dark:text-indigo-400 tabular-nums">
                          {share.toFixed(1)}%
                        </span>
                      </div>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>
      </div>

      {/* Largest Individual Expenses */}
      {topExpenses.length > 0 && (
        <div className="wealth-card p-6">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white">Largest Single Expenses</h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Highest-value individual outflows from your recorded statements
              </p>
            </div>
          </div>
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {topExpenses.map((tx: any, idx: number) => (
              <div
                key={tx.transaction_hash || idx}
                className="p-4 rounded-2xl bg-slate-100/80 dark:bg-[#1B1D24] border border-slate-200 dark:border-white/[0.05] flex items-start justify-between gap-3"
              >
                <div className="min-w-0">
                  <div className="text-sm font-semibold text-slate-900 dark:text-white truncate">
                    {tx.merchant || tx.description}
                  </div>
                  <div className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">
                    {tx.date} • {tx.category || 'Other'}
                  </div>
                </div>
                <span className="inline-flex items-center gap-0.5 text-sm font-bold text-rose-600 dark:text-rose-400 tabular-nums shrink-0">
                  {formatMoney(tx.amount || 0, tx.currency || currency)}
                  <ArrowUpRight className="w-3.5 h-3.5" />
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
