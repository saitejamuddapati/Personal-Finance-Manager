import React, { useEffect, useState } from 'react';
import { Repeat, Sparkles, Plus, Trash2, CalendarClock } from 'lucide-react';
import { api } from '../lib/api';
import { formatMoney } from '../lib/format';
import { SubscriptionItem } from '../types';

interface SubscriptionsPageProps {
  currency: string;
  refreshTick: number;
  onDataChanged: () => void;
}

export const SubscriptionsPage: React.FC<SubscriptionsPageProps> = ({
  currency,
  refreshTick,
  onDataChanged,
}) => {
  const [subscriptions, setSubscriptions] = useState<SubscriptionItem[]>([]);
  const [upcoming, setUpcoming] = useState<any[]>([]);
  const [monthlyTotal, setMonthlyTotal] = useState(0);
  const [yearlyTotal, setYearlyTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [scanMsg, setScanMsg] = useState('');

  const [merchant, setMerchant] = useState('');
  const [amount, setAmount] = useState('');
  const [frequency, setFrequency] = useState<'monthly' | 'yearly' | 'quarterly' | 'weekly'>('monthly');

  const fetchSubs = () => {
    setLoading(true);
    api
      .request<any>('/subscriptions')
      .then((res) => {
        setSubscriptions(res.subscriptions || []);
        setUpcoming(res.upcoming_charges || []);
        setMonthlyTotal(res.total_monthly || 0);
        setYearlyTotal(res.total_yearly || 0);
      })
      .catch((err: any) => setScanMsg(err?.message || 'Unable to load subscriptions right now.'))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    fetchSubs();
  }, [refreshTick]);

  const handleScan = async () => {
    setScanMsg('Scanning statement history for recurring payments...');
    try {
      const res = await api.request<any>('/subscriptions/detect', { method: 'POST' });
      setSubscriptions(res.subscriptions || []);
      setUpcoming(res.upcoming_charges || []);
      setMonthlyTotal(res.total_monthly || 0);
      setYearlyTotal(res.total_yearly || 0);
      setScanMsg(`Scan complete: found ${res.detected_candidates || 0} recurring patterns.`);
      onDataChanged();
    } catch (err: any) {
      setScanMsg(err?.message || 'Subscription scan failed.');
    }
  };

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    const num = parseFloat(amount);
    if (!merchant.trim() || isNaN(num) || num <= 0) return;
    try {
      await api.request('/subscriptions', {
        method: 'POST',
        body: JSON.stringify({ merchant: merchant.trim(), amount: num, frequency, currency }),
      });
      setMerchant('');
      setAmount('');
      onDataChanged();
      fetchSubs();
    } catch (err: any) {
      setScanMsg(err?.message || 'Could not add subscription.');
    }
  };

  const handleStatusChange = async (id: string, status: 'active' | 'paused' | 'cancelled') => {
    try {
      await api.request(`/subscriptions/${id}`, {
        method: 'PATCH',
        body: JSON.stringify({ status }),
      });
      onDataChanged();
      fetchSubs();
    } catch (err: any) {
      setScanMsg(err?.message || 'Could not update subscription status.');
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await api.request(`/subscriptions/${id}`, { method: 'DELETE' });
      onDataChanged();
      fetchSubs();
    } catch (err: any) {
      setScanMsg(err?.message || 'Could not delete subscription.');
    }
  };

  const activeCount = subscriptions.filter((s) => s.status === 'active').length;

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white tracking-tight">
            Recurring Bills & Subscriptions
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
            Monitor active memberships, upcoming renewals, and annualized fixed commitments
          </p>
        </div>
        <button onClick={handleScan} className="wealth-btn-accent text-xs flex items-center gap-2">
          <Sparkles className="w-3.5 h-3.5" /> Scan Statements for Bills
        </button>
      </div>

      {scanMsg && (
        <div className="wealth-card px-4 py-3 text-xs font-medium text-emerald-700 dark:text-emerald-400 border-emerald-500/25">
          {scanMsg}
        </div>
      )}

      {/* KPI Strip */}
      <div className="grid sm:grid-cols-3 gap-4">
        <div className="wealth-card p-5">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            Monthly Recurring
          </div>
          <div className="text-2xl font-bold text-slate-900 dark:text-white tabular-nums mt-1.5">
            {formatMoney(monthlyTotal, currency)}
          </div>
          <div className="text-xs text-slate-500 dark:text-slate-400 mt-1">{activeCount} active commitments</div>
        </div>
        <div className="wealth-card p-5">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            Annualized Cost
          </div>
          <div className="text-2xl font-bold text-indigo-600 dark:text-indigo-400 tabular-nums mt-1.5">
            {formatMoney(yearlyTotal, currency)}
          </div>
          <div className="text-xs text-slate-500 dark:text-slate-400 mt-1">12-month projected obligation</div>
        </div>
        <div className="wealth-card p-5">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            Upcoming Renewals (30d)
          </div>
          <div className="text-2xl font-bold text-slate-900 dark:text-white tabular-nums mt-1.5">{upcoming.length}</div>
          <div className="text-xs text-slate-500 dark:text-slate-400 mt-1">Scheduled within next month</div>
        </div>
      </div>

      {/* Add Manual Subscription */}
      <form onSubmit={handleAdd} className="wealth-card p-5">
        <h2 className="text-sm font-bold text-slate-900 dark:text-white mb-3.5">Add Recurring Bill</h2>
        <div className="grid sm:grid-cols-4 gap-3">
          <input
            type="text"
            value={merchant}
            onChange={(e) => setMerchant(e.target.value)}
            placeholder="Service name (e.g. Netflix)"
            className="wealth-input rounded-xl px-3.5 py-2.5 text-sm"
            required
          />
          <input
            type="number"
            min="1"
            step="0.01"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            placeholder={`Amount (${currency})`}
            className="wealth-input rounded-xl px-3.5 py-2.5 text-sm"
            required
          />
          <select
            value={frequency}
            onChange={(e) => setFrequency(e.target.value as any)}
            className="wealth-input rounded-xl px-3.5 py-2.5 text-sm"
          >
            <option value="monthly">Monthly</option>
            <option value="quarterly">Quarterly</option>
            <option value="yearly">Yearly</option>
            <option value="weekly">Weekly</option>
          </select>
          <button type="submit" className="wealth-btn-primary text-sm flex items-center justify-center gap-1.5 py-2.5">
            <Plus className="w-4 h-4" /> Add Subscription
          </button>
        </div>
      </form>

      {/* Upcoming Renewals */}
      {upcoming.length > 0 && (
        <div className="wealth-card p-5">
          <h3 className="text-sm font-bold text-slate-900 dark:text-white flex items-center gap-2 mb-3">
            <CalendarClock className="w-4 h-4 text-indigo-500 dark:text-indigo-400" /> Upcoming Due Dates
          </h3>
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {upcoming.map((u) => (
              <div
                key={u.sub_id}
                className="p-3.5 rounded-2xl bg-slate-100/80 dark:bg-[#1B1D24] border border-slate-200 dark:border-white/[0.06] flex items-center justify-between"
              >
                <div>
                  <div className="text-sm font-semibold text-slate-900 dark:text-white">{u.merchant}</div>
                  <div className="text-[11px] text-slate-500 dark:text-slate-400">
                    Due {u.next_charge} ({u.days_until === 0 ? 'Today' : `in ${u.days_until}d`})
                  </div>
                </div>
                <span className="text-sm font-bold text-slate-900 dark:text-white tabular-nums">
                  {formatMoney(u.amount, u.currency || currency)}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Subscription List */}
      <div className="wealth-card p-6">
        {loading ? (
          <div className="h-32 animate-pulse rounded-2xl bg-slate-100 dark:bg-[#1B1D24]" />
        ) : subscriptions.length === 0 ? (
          <div className="py-10 text-center text-sm text-slate-500 dark:text-slate-400">
            No subscriptions tracked yet. Click &ldquo;Scan Statements for Bills&rdquo; or add one manually.
          </div>
        ) : (
          <div className="grid sm:grid-cols-2 gap-3.5">
            {subscriptions.map((sub) => (
              <div
                key={sub.sub_id}
                className="p-4 rounded-2xl bg-slate-100/80 dark:bg-[#1B1D24] border border-slate-200 dark:border-white/[0.06] flex items-center justify-between gap-3"
              >
                <div className="flex items-center gap-3 min-w-0">
                  <div className="w-10 h-10 rounded-xl bg-indigo-500/12 text-indigo-600 dark:text-indigo-400 flex items-center justify-center shrink-0">
                    <Repeat className="w-4 h-4" />
                  </div>
                  <div className="min-w-0">
                    <div className="text-sm font-bold text-slate-900 dark:text-white truncate">{sub.merchant}</div>
                    <div className="text-[11px] text-slate-500 dark:text-slate-400 capitalize">
                      {sub.frequency} • Last: {sub.last_charged}
                    </div>
                  </div>
                </div>

                <div className="flex items-center gap-2.5 shrink-0">
                  <span className="text-sm font-bold text-slate-900 dark:text-white tabular-nums">
                    {formatMoney(sub.amount, sub.currency || currency)}
                  </span>
                  <select
                    value={sub.status}
                    onChange={(e) => handleStatusChange(sub.sub_id, e.target.value as any)}
                    className="wealth-input rounded-lg px-2 py-1 text-[11px] font-medium"
                  >
                    <option value="active">Active</option>
                    <option value="paused">Paused</option>
                    <option value="cancelled">Cancelled</option>
                  </select>
                  <button
                    onClick={() => handleDelete(sub.sub_id)}
                    className="p-1.5 rounded-lg text-slate-400 hover:text-rose-500 hover:bg-rose-500/10 transition"
                    title="Delete"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
