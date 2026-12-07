import React, { useEffect, useState } from 'react';
import { Target, Landmark, Plus, Trash2, Zap, KeyRound, CheckCircle2, ArrowUpRight } from 'lucide-react';
import { api } from '../lib/api';
import { formatMoney } from '../lib/format';
import { LinkedAccount, SavingsGoal } from '../types';

interface WealthGoalsPageProps {
  currency: string;
  refreshTick: number;
  onDataChanged: () => void;
}

export const WealthGoalsPage: React.FC<WealthGoalsPageProps> = ({
  currency,
  refreshTick,
  onDataChanged,
}) => {
  const [goals, setGoals] = useState<SavingsGoal[]>([]);
  const [accounts, setAccounts] = useState<LinkedAccount[]>([]);
  const [netWorth, setNetWorth] = useState({ total_assets: 0, total_liabilities: 0, net_worth: 0 });
  const [syncEvents, setSyncEvents] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  // Goal form
  const [goalName, setGoalName] = useState('');
  const [goalTarget, setGoalTarget] = useState('');
  const [goalInitial, setGoalInitial] = useState('');
  const [goalMonthly, setGoalMonthly] = useState('');

  // Account form
  const [accName, setAccName] = useState('');
  const [accType, setAccType] = useState<'bank' | 'upi' | 'credit_card' | 'investment' | 'loan' | 'wallet'>('bank');
  const [accInstitution, setAccInstitution] = useState('');
  const [accVpa, setAccVpa] = useState('');
  const [accBalance, setAccBalance] = useState('');

  // Sync key banner + Instant UPI test feedback
  const [createdKeyInfo, setCreatedKeyInfo] = useState<{ endpoint: string; secret: string } | null>(null);
  const [testAccountId, setTestAccountId] = useState('');
  const [testMerchant, setTestMerchant] = useState('Swiggy');
  const [testAmount, setTestAmount] = useState('450');
  const [testType, setTestType] = useState<'debit' | 'credit'>('debit');
  const [syncNotice, setSyncNotice] = useState('');

  const fetchAll = () => {
    setLoading(true);
    Promise.all([
      api.request<{ goals: SavingsGoal[] }>('/goals'),
      api.request<any>('/accounts'),
      api.request<{ events: any[] }>('/accounts/webhook-events'),
    ])
      .then(([gRes, aRes, eRes]) => {
        setGoals(gRes.goals || []);
        const accts: LinkedAccount[] = aRes.accounts || [];
        setAccounts(accts);
        if (accts.length > 0 && !testAccountId) {
          setTestAccountId(accts[0].account_id);
        }
        setNetWorth({
          total_assets: aRes.total_assets || 0,
          total_liabilities: aRes.total_liabilities || 0,
          net_worth: aRes.net_worth || 0,
        });
        setSyncEvents(eRes.events || []);
      })
      .catch((err: any) => setSyncNotice(err?.message || 'Unable to load goals & accounts.'))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    fetchAll();
  }, [refreshTick]);

  const handleCreateGoal = async (e: React.FormEvent) => {
    e.preventDefault();
    const target = parseFloat(goalTarget);
    if (!goalName.trim() || isNaN(target) || target <= 0) return;
    try {
      await api.request('/goals', {
        method: 'POST',
        body: JSON.stringify({
          name: goalName.trim(),
          target_amount: target,
          current_amount: parseFloat(goalInitial) || 0,
          monthly_contribution: parseFloat(goalMonthly) || 0,
          currency,
        }),
      });
      setGoalName('');
      setGoalTarget('');
      setGoalInitial('');
      setGoalMonthly('');
      onDataChanged();
      fetchAll();
    } catch (err: any) {
      setSyncNotice(err?.message || 'Could not create goal.');
    }
  };

  const handleContribute = async (goalId: string) => {
    const val = window.prompt(`Enter contribution amount (${currency}):`, '5000');
    const num = val ? parseFloat(val) : 0;
    if (!num || isNaN(num) || num <= 0) return;
    try {
      await api.request(`/goals/${goalId}/contribute`, {
        method: 'POST',
        body: JSON.stringify({ amount: num }),
      });
      onDataChanged();
      fetchAll();
    } catch (err: any) {
      setSyncNotice(err?.message || 'Could not record contribution.');
    }
  };

  const handleDeleteGoal = async (goalId: string) => {
    try {
      await api.request(`/goals/${goalId}`, { method: 'DELETE' });
      onDataChanged();
      fetchAll();
    } catch (err: any) {
      setSyncNotice(err?.message || 'Could not delete goal.');
    }
  };

  const handleCreateAccount = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!accName.trim()) return;
    try {
      const res = await api.request<any>('/accounts', {
        method: 'POST',
        body: JSON.stringify({
          account_name: accName.trim(),
          account_type: accType,
          institution: accInstitution.trim() || undefined,
          upi_vpa: accVpa.trim() || undefined,
          balance: parseFloat(accBalance) || 0,
          currency,
        }),
      });
      if (res.webhook_secret) {
        setCreatedKeyInfo({ endpoint: res.webhook_endpoint, secret: res.webhook_secret });
      }
      setAccName('');
      setAccInstitution('');
      setAccVpa('');
      setAccBalance('');
      onDataChanged();
      fetchAll();
    } catch (err: any) {
      setSyncNotice(err?.message || 'Could not connect account.');
    }
  };

  const handleDeleteAccount = async (id: string) => {
    try {
      await api.request(`/accounts/${id}`, { method: 'DELETE' });
      onDataChanged();
      fetchAll();
    } catch (err: any) {
      setSyncNotice(err?.message || 'Could not remove account.');
    }
  };

  const handleSimulateUpi = async (e: React.FormEvent) => {
    e.preventDefault();
    const amt = parseFloat(testAmount);
    if (!testAccountId || !testMerchant.trim() || isNaN(amt) || amt <= 0) return;
    setSyncNotice('Processing instant UPI payment sync...');
    try {
      await api.request<any>(`/accounts/${testAccountId}/simulate-upi`, {
        method: 'POST',
        body: JSON.stringify({
          amount: amt,
          merchant: testMerchant.trim(),
          transaction_type: testType,
          payee_vpa: `${testMerchant.trim().toLowerCase().replace(/\s+/g, '')}@upi`,
        }),
      });
      setSyncNotice(`Synced ${testType === 'credit' ? 'receipt' : 'payment'} for ${testMerchant.trim()} (${formatMoney(amt, currency)}).`);
      onDataChanged();
      fetchAll();
    } catch (err: any) {
      setSyncNotice(err?.message || 'Instant sync failed.');
    }
  };

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white tracking-tight">
          Goals, Net Worth & Connected Accounts
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
          Build savings milestones, track assets and liabilities, and connect automatic Bank or UPI feeds
        </p>
      </div>

      {/* Net Worth Summary Strip */}
      <div className="grid sm:grid-cols-3 gap-4">
        <div className="wealth-card p-5">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            Total Net Worth
          </div>
          <div className="text-2xl font-bold text-slate-900 dark:text-white tabular-nums mt-1.5">
            {formatMoney(netWorth.net_worth, currency)}
          </div>
          <div className="text-xs text-slate-500 dark:text-slate-400 mt-1">{accounts.length} connected accounts</div>
        </div>
        <div className="wealth-card p-5">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            Total Assets
          </div>
          <div className="text-2xl font-bold text-emerald-600 dark:text-emerald-400 tabular-nums mt-1.5">
            {formatMoney(netWorth.total_assets, currency)}
          </div>
          <div className="text-xs text-slate-500 dark:text-slate-400 mt-1">Bank, UPI, wallets & investments</div>
        </div>
        <div className="wealth-card p-5">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            Total Liabilities
          </div>
          <div className="text-2xl font-bold text-rose-600 dark:text-rose-400 tabular-nums mt-1.5">
            {formatMoney(netWorth.total_liabilities, currency)}
          </div>
          <div className="text-xs text-slate-500 dark:text-slate-400 mt-1">Credit cards & loans</div>
        </div>
      </div>

      {/* Savings Goals Section */}
      <div className="wealth-card p-6 space-y-5">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Target className="w-4 h-4 text-indigo-500 dark:text-indigo-400" /> Savings Goals
          </h2>
          <span className="text-xs text-slate-500 dark:text-slate-400">{goals.length} active milestones</span>
        </div>

        <form onSubmit={handleCreateGoal} className="grid sm:grid-cols-2 lg:grid-cols-5 gap-3">
          <input
            type="text"
            value={goalName}
            onChange={(e) => setGoalName(e.target.value)}
            placeholder="Goal title (e.g. Emergency Fund)"
            className="wealth-input rounded-xl px-3.5 py-2.5 text-sm"
            required
          />
          <input
            type="number"
            min="1"
            value={goalTarget}
            onChange={(e) => setGoalTarget(e.target.value)}
            placeholder={`Target (${currency})`}
            className="wealth-input rounded-xl px-3.5 py-2.5 text-sm"
            required
          />
          <input
            type="number"
            min="0"
            value={goalInitial}
            onChange={(e) => setGoalInitial(e.target.value)}
            placeholder="Saved so far (optional)"
            className="wealth-input rounded-xl px-3.5 py-2.5 text-sm"
          />
          <input
            type="number"
            min="0"
            value={goalMonthly}
            onChange={(e) => setGoalMonthly(e.target.value)}
            placeholder="Monthly target (optional)"
            className="wealth-input rounded-xl px-3.5 py-2.5 text-sm"
          />
          <button type="submit" className="wealth-btn-primary text-sm flex items-center justify-center gap-1.5 py-2.5">
            <Plus className="w-4 h-4" /> Create Goal
          </button>
        </form>

        {loading ? (
          <div className="h-24 animate-pulse rounded-2xl bg-slate-100 dark:bg-[#1B1D24]" />
        ) : goals.length === 0 ? (
          <p className="text-sm text-slate-500 dark:text-slate-400 text-center py-6">
            No savings goals created yet. Add your first target above.
          </p>
        ) : (
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {goals.map((g) => (
              <div
                key={g.goal_id}
                className="p-4 rounded-2xl bg-slate-100/80 dark:bg-[#1B1D24] border border-slate-200 dark:border-white/[0.06] flex flex-col justify-between gap-3"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h3 className="text-sm font-bold text-slate-900 dark:text-white">{g.name}</h3>
                    <div className="text-xs text-slate-500 dark:text-slate-400 mt-0.5 tabular-nums">
                      {formatMoney(g.current_amount, g.currency || currency)} of{' '}
                      {formatMoney(g.target_amount, g.currency || currency)}
                    </div>
                  </div>
                  <button
                    onClick={() => handleDeleteGoal(g.goal_id)}
                    className="p-1.5 rounded-lg text-slate-400 hover:text-rose-500 hover:bg-rose-500/10 transition"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>

                <div>
                  <div className="h-2 w-full rounded-full bg-slate-200 dark:bg-white/[0.06] overflow-hidden">
                    <div
                      className="h-full rounded-full bg-gradient-to-r from-[#6366F1] to-[#4ADE80]"
                      style={{ width: `${Math.min(100, g.progress_pct || 0)}%` }}
                    />
                  </div>
                  <div className="flex items-center justify-between text-xs mt-2">
                    <span className="font-semibold text-indigo-600 dark:text-indigo-400 tabular-nums">
                      {(g.progress_pct || 0).toFixed(1)}%
                    </span>
                    <button
                      onClick={() => handleContribute(g.goal_id)}
                      className="text-xs font-semibold text-emerald-600 dark:text-emerald-400 hover:underline flex items-center gap-0.5"
                    >
                      + Add Funds <ArrowUpRight className="w-3 h-3" />
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Connected Bank & UPI Accounts */}
      <div className="grid lg:grid-cols-12 gap-5">
        <div className="lg:col-span-7 wealth-card p-6 space-y-5">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <Landmark className="w-4 h-4 text-emerald-500" /> Connected Bank & UPI Accounts
            </h2>
          </div>

          <form onSubmit={handleCreateAccount} className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
            <input
              type="text"
              value={accName}
              onChange={(e) => setAccName(e.target.value)}
              placeholder="Account label (e.g. HDFC Primary)"
              className="wealth-input rounded-xl px-3.5 py-2.5 text-sm"
              required
            />
            <select
              value={accType}
              onChange={(e) => setAccType(e.target.value as any)}
              className="wealth-input rounded-xl px-3.5 py-2.5 text-sm"
            >
              <option value="bank">Bank Account</option>
              <option value="upi">UPI Wallet</option>
              <option value="investment">Investment</option>
              <option value="wallet">Digital Wallet</option>
              <option value="credit_card">Credit Card</option>
              <option value="loan">Loan</option>
            </select>
            <input
              type="text"
              value={accInstitution}
              onChange={(e) => setAccInstitution(e.target.value)}
              placeholder="Bank / Provider name"
              className="wealth-input rounded-xl px-3.5 py-2.5 text-sm"
            />
            <input
              type="text"
              value={accVpa}
              onChange={(e) => setAccVpa(e.target.value)}
              placeholder="UPI ID (optional)"
              className="wealth-input rounded-xl px-3.5 py-2.5 text-sm"
            />
            <input
              type="number"
              step="0.01"
              value={accBalance}
              onChange={(e) => setAccBalance(e.target.value)}
              placeholder={`Current balance (${currency})`}
              className="wealth-input rounded-xl px-3.5 py-2.5 text-sm"
            />
            <button type="submit" className="wealth-btn-accent text-sm flex items-center justify-center gap-1.5 py-2.5">
              <KeyRound className="w-4 h-4" /> Connect & Generate Sync Key
            </button>
          </form>

          {createdKeyInfo && (
            <div className="p-4 rounded-2xl bg-emerald-500/10 border border-emerald-500/25 text-xs space-y-1.5">
              <div className="font-bold text-emerald-700 dark:text-emerald-300 flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4" /> Automatic Feed Key Ready — Save This Once
              </div>
              <div className="text-slate-600 dark:text-slate-300 break-all">
                Feed Endpoint: <code className="font-mono">{createdKeyInfo.endpoint}</code>
              </div>
              <div className="text-slate-600 dark:text-slate-300 break-all">
                Signing Key: <code className="font-mono">{createdKeyInfo.secret}</code>
              </div>
            </div>
          )}

          <div className="space-y-2.5">
            {accounts.map((a) => (
              <div
                key={a.account_id}
                className="p-4 rounded-2xl bg-slate-100/80 dark:bg-[#1B1D24] border border-slate-200 dark:border-white/[0.06] flex items-center justify-between gap-3"
              >
                <div>
                  <div className="text-sm font-bold text-slate-900 dark:text-white">{a.account_name}</div>
                  <div className="text-[11px] text-slate-500 dark:text-slate-400">
                    {a.institution || a.account_type.toUpperCase()}
                    {a.upi_vpa ? ` • ${a.upi_vpa}` : ''}
                  </div>
                </div>
                <div className="flex items-center gap-3">
                  <span className="text-sm font-bold text-slate-900 dark:text-white tabular-nums">
                    {formatMoney(a.balance, a.currency || currency)}
                  </span>
                  <button
                    onClick={() => handleDeleteAccount(a.account_id)}
                    className="p-1.5 rounded-lg text-slate-400 hover:text-rose-500 hover:bg-rose-500/10 transition"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Instant UPI Payment Sync & Recent Feed */}
        <div className="lg:col-span-5 wealth-card p-6 space-y-5">
          <div>
            <h2 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <Zap className="w-4 h-4 text-indigo-500 dark:text-indigo-400" /> Instant UPI Payment Test
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
              Verify live payment auto-recording and balance synchronization on a connected account
            </p>
          </div>

          <form onSubmit={handleSimulateUpi} className="space-y-3">
            <select
              value={testAccountId}
              onChange={(e) => setTestAccountId(e.target.value)}
              className="wealth-input w-full rounded-xl px-3.5 py-2.5 text-sm"
              disabled={accounts.length === 0}
            >
              {accounts.length === 0 ? (
                <option value="">Connect an account first</option>
              ) : (
                accounts.map((a) => (
                  <option key={a.account_id} value={a.account_id}>
                    {a.account_name} ({formatMoney(a.balance, a.currency || currency)})
                  </option>
                ))
              )}
            </select>
            <div className="grid grid-cols-2 gap-3">
              <input
                type="text"
                value={testMerchant}
                onChange={(e) => setTestMerchant(e.target.value)}
                placeholder="Merchant"
                className="wealth-input rounded-xl px-3.5 py-2.5 text-sm"
                required
              />
              <input
                type="number"
                min="1"
                step="0.01"
                value={testAmount}
                onChange={(e) => setTestAmount(e.target.value)}
                placeholder="Amount"
                className="wealth-input rounded-xl px-3.5 py-2.5 text-sm"
                required
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <select
                value={testType}
                onChange={(e) => setTestType(e.target.value as any)}
                className="wealth-input rounded-xl px-3.5 py-2.5 text-sm"
              >
                <option value="debit">Payment Sent (Debit)</option>
                <option value="credit">Money Received (Credit)</option>
              </select>
              <button
                type="submit"
                disabled={accounts.length === 0}
                className="wealth-btn-primary text-sm py-2.5 disabled:opacity-40"
              >
                Send Test Event
              </button>
            </div>
          </form>

          {syncNotice && (
            <div className="p-3 rounded-xl bg-indigo-500/10 border border-indigo-500/20 text-xs text-indigo-700 dark:text-indigo-300">
              {syncNotice}
            </div>
          )}

          <div className="pt-2 border-t border-slate-200 dark:border-white/[0.06]">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 mb-2.5">
              Recent Sync Activity
            </div>
            {syncEvents.length === 0 ? (
              <p className="text-xs text-slate-500 dark:text-slate-400">No automated sync events recorded yet.</p>
            ) : (
              <div className="space-y-2 max-h-48 overflow-y-auto pr-1">
                {syncEvents.slice(0, 6).map((ev, i) => (
                  <div
                    key={ev.event_id || i}
                    className="p-2.5 rounded-xl bg-slate-100/80 dark:bg-[#1B1D24] border border-slate-200 dark:border-white/[0.05] flex items-center justify-between text-xs"
                  >
                    <span className="font-mono text-slate-600 dark:text-slate-300 truncate max-w-[170px]">
                      {ev.idempotency_key}
                    </span>
                    <span className="px-2 py-0.5 rounded-full bg-emerald-500/12 text-emerald-700 dark:text-emerald-400 font-semibold text-[10px]">
                      {ev.status || 'Synced'}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
