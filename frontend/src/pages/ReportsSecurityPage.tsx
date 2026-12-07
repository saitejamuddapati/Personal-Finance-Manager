import React, { useEffect, useState } from 'react';
import {
  FileText,
  Download,
  ShieldCheck,
  KeyRound,
  LogOut,
  Trash2,
  Activity,
  CheckCircle2,
  AlertTriangle,
} from 'lucide-react';
import { api } from '../lib/api';
import { formatMoney } from '../lib/format';

interface ReportsSecurityPageProps {
  currency: string;
  refreshTick: number;
  onDataChanged: () => void;
  onLogoutAll: () => void;
}

const AUDIT_LABELS: Record<string, string> = {
  USER_LOGIN: 'Signed in to account',
  USER_REGISTERED: 'Account created',
  PASSWORD_CHANGED: 'Password updated',
  LOGOUT_ALL_SESSIONS: 'Signed out all connected devices',
  TRANSACTION_CREATED: 'Manual transaction recorded',
  TRANSACTION_UPDATED: 'Transaction details updated',
  TRANSACTION_DELETED: 'Transaction removed',
  FILE_UPLOADED: 'Bank statement imported',
  ACCOUNT_LINKED: 'Bank or UPI account connected',
  WEBHOOK_TX_INGESTED: 'Automatic payment synced',
  ACCOUNT_DATA_WIPED: 'Account records cleared',
};

export const ReportsSecurityPage: React.FC<ReportsSecurityPageProps> = ({
  currency,
  refreshTick,
  onDataChanged,
  onLogoutAll,
}) => {
  const [report, setReport] = useState<any>(null);
  const [controls, setControls] = useState<any[]>([]);
  const [sessions, setSessions] = useState<any[]>([]);
  const [auditLogs, setAuditLogs] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  const [curPassword, setCurPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [pwMsg, setPwMsg] = useState('');

  const [wipePassword, setWipePassword] = useState('');
  const [wipePhrase, setWipePhrase] = useState('');
  const [wipeMsg, setWipeMsg] = useState('');

  const loadAll = () => {
    setLoading(true);
    Promise.all([
      api.request<any>('/analytics/report'),
      api.request<{ controls: any[] }>('/auth/security-checklist'),
      api.request<{ sessions: any[] }>('/auth/sessions'),
      api.request<{ logs: any[] }>('/auth/audit-logs?limit=20'),
    ])
      .then(([rep, chk, ses, log]) => {
        setReport(rep || null);
        setControls(chk.controls || []);
        setSessions(ses.sessions || []);
        setAuditLogs(log.logs || []);
      })
      .catch((err: any) => setPwMsg(err?.message || 'Unable to load statements & security details.'))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadAll();
  }, [refreshTick]);

  const handlePasswordChange = async (e: React.FormEvent) => {
    e.preventDefault();
    setPwMsg('');
    try {
      await api.request('/auth/change-password', {
        method: 'POST',
        body: JSON.stringify({ current_password: curPassword, new_password: newPassword }),
      });
      setCurPassword('');
      setNewPassword('');
      setPwMsg('Password updated successfully.');
      loadAll();
    } catch (err: any) {
      setPwMsg(err?.message || 'Could not update password.');
    }
  };

  const handleRevokeAll = async () => {
    try {
      await api.request('/auth/logout-all', { method: 'POST' });
    } catch {
      /* proceed to local logout */
    }
    onLogoutAll();
  };

  const handleWipeData = async (e: React.FormEvent) => {
    e.preventDefault();
    setWipeMsg('');
    try {
      await api.request('/ai/account-data', {
        method: 'DELETE',
        body: JSON.stringify({ password: wipePassword, confirmation: wipePhrase }),
      });
      setWipePassword('');
      setWipePhrase('');
      setWipeMsg('All financial records cleared from your private workspace.');
      onDataChanged();
      loadAll();
    } catch (err: any) {
      setWipeMsg(err?.message || 'Verification failed. Check password and phrase.');
    }
  };

  const summary = report?.summary || {};
  const health = report?.health_score || {};
  const period = report?.period || {};

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white tracking-tight">
            Statements & Account Security
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
            Official PDF financial summaries, active privacy safeguards, device sessions, and activity logs
          </p>
        </div>
        <button
          onClick={() => api.downloadBlob('/analytics/report/pdf', 'financial_statement.pdf')}
          className="wealth-btn-accent text-xs flex items-center gap-2"
        >
          <Download className="w-4 h-4" /> Download PDF Statement
        </button>
      </div>

      {/* Financial Statement Summary Card */}
      <div className="wealth-card p-6">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-5">
          <div className="flex items-center gap-2.5">
            <FileText className="w-4 h-4 text-emerald-500" />
            <h2 className="text-base font-bold text-slate-900 dark:text-white">
              Financial Statement {period.start && period.end ? `(${period.start} to ${period.end})` : ''}
            </h2>
          </div>
          {health.grade && (
            <span className="text-xs font-semibold px-3 py-1 rounded-full bg-emerald-500/12 text-emerald-700 dark:text-emerald-400">
              Financial Health: {health.grade} ({health.overall_score || 0}/100)
            </span>
          )}
        </div>

        {loading ? (
          <div className="h-24 animate-pulse rounded-2xl bg-slate-100 dark:bg-[#1B1D24]" />
        ) : (
          <div className="grid sm:grid-cols-3 gap-4">
            <div className="p-4 rounded-2xl bg-slate-100/80 dark:bg-[#1B1D24] border border-slate-200 dark:border-white/[0.06]">
              <div className="text-xs text-slate-500 dark:text-slate-400">Period Income</div>
              <div className="text-2xl font-bold text-emerald-600 dark:text-emerald-400 tabular-nums mt-1">
                {formatMoney(summary.total_income || 0, currency)}
              </div>
            </div>
            <div className="p-4 rounded-2xl bg-slate-100/80 dark:bg-[#1B1D24] border border-slate-200 dark:border-white/[0.06]">
              <div className="text-xs text-slate-500 dark:text-slate-400">Period Expenses</div>
              <div className="text-2xl font-bold text-rose-600 dark:text-rose-400 tabular-nums mt-1">
                {formatMoney(summary.total_spending || 0, currency)}
              </div>
            </div>
            <div className="p-4 rounded-2xl bg-slate-100/80 dark:bg-[#1B1D24] border border-slate-200 dark:border-white/[0.06]">
              <div className="text-xs text-slate-500 dark:text-slate-400">Net Cash Flow</div>
              <div className="text-2xl font-bold text-slate-900 dark:text-white tabular-nums mt-1">
                {formatMoney((summary.total_income || 0) - (summary.total_spending || 0), currency)}
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Security Controls Grid */}
      <div className="wealth-card p-6">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-emerald-500" /> Active Security & Privacy Safeguards
          </h2>
          <span className="text-xs font-medium text-emerald-600 dark:text-emerald-400">
            {controls.length} protections active
          </span>
        </div>
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
          {controls.map((c) => (
            <div
              key={c.id}
              className="p-3.5 rounded-2xl bg-slate-100/80 dark:bg-[#1B1D24] border border-slate-200 dark:border-white/[0.06] flex items-start justify-between gap-2"
            >
              <span className="text-xs font-medium text-slate-800 dark:text-slate-200 leading-snug">{c.name}</span>
              <span className="inline-flex items-center gap-1 text-[10px] font-semibold px-2 py-0.5 rounded-full bg-emerald-500/12 text-emerald-700 dark:text-emerald-400 shrink-0">
                <CheckCircle2 className="w-3 h-3" /> Active
              </span>
            </div>
          ))}
        </div>
      </div>

      {/* Credentials, Sessions & Audit Log */}
      <div className="grid lg:grid-cols-12 gap-5">
        {/* Password & Sessions */}
        <div className="lg:col-span-5 space-y-5">
          <form onSubmit={handlePasswordChange} className="wealth-card p-5 space-y-3">
            <h3 className="text-sm font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <KeyRound className="w-4 h-4 text-indigo-500 dark:text-indigo-400" /> Change Account Password
            </h3>
            <input
              type="password"
              value={curPassword}
              onChange={(e) => setCurPassword(e.target.value)}
              placeholder="Current password"
              className="wealth-input w-full rounded-xl px-3.5 py-2.5 text-sm"
              required
            />
            <input
              type="password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              placeholder="New password (8+ chars, upper, lower, digit)"
              className="wealth-input w-full rounded-xl px-3.5 py-2.5 text-sm"
              required
            />
            {pwMsg && <p className="text-xs font-medium text-indigo-600 dark:text-indigo-400">{pwMsg}</p>}
            <button type="submit" className="wealth-btn-primary w-full text-sm py-2.5">
              Update Password
            </button>
          </form>

          <div className="wealth-card p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">Connected Sessions ({sessions.length})</h3>
              <button
                onClick={handleRevokeAll}
                className="text-xs font-semibold text-rose-600 dark:text-rose-400 hover:underline flex items-center gap-1"
              >
                <LogOut className="w-3.5 h-3.5" /> Sign Out All Devices
              </button>
            </div>
            <div className="space-y-2 max-h-44 overflow-y-auto">
              {sessions.map((s, i) => (
                <div
                  key={s.session_id || i}
                  className="p-3 rounded-xl bg-slate-100/80 dark:bg-[#1B1D24] border border-slate-200 dark:border-white/[0.05] text-xs flex items-center justify-between"
                >
                  <span className="text-slate-700 dark:text-slate-300 truncate">{s.device_label || 'Web Session'}</span>
                  <span className="text-slate-400 text-[11px]">{String(s.created_at || '').slice(0, 10)}</span>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Account Activity Log */}
        <div className="lg:col-span-7 wealth-card p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <Activity className="w-4 h-4 text-emerald-500" /> Recent Account Activity
            </h3>
            <span className="text-xs text-slate-400">{auditLogs.length} events</span>
          </div>
          <div className="space-y-2 max-h-80 overflow-y-auto pr-1">
            {auditLogs.length === 0 ? (
              <p className="text-xs text-slate-500 dark:text-slate-400 py-8 text-center">No recent security activity.</p>
            ) : (
              auditLogs.map((l, i) => (
                <div
                  key={l.log_id || i}
                  className="p-3 rounded-xl bg-slate-100/80 dark:bg-[#1B1D24] border border-slate-200 dark:border-white/[0.05] flex items-center justify-between gap-3 text-xs"
                >
                  <span className="font-medium text-slate-800 dark:text-slate-200">
                    {AUDIT_LABELS[l.event_type] || l.event_type}
                  </span>
                  <span className="text-slate-400 tabular-nums shrink-0">
                    {String(l.timestamp || '').replace('T', ' ').slice(0, 16)}
                  </span>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Clear Account Data */}
      <form onSubmit={handleWipeData} className="wealth-card p-6 border-rose-500/20 space-y-4">
        <div className="flex items-start gap-3">
          <AlertTriangle className="w-5 h-5 text-rose-500 shrink-0 mt-0.5" />
          <div>
            <h3 className="text-sm font-bold text-rose-600 dark:text-rose-400">Clear All Personal Financial Data</h3>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
              Permanently deletes your transactions, budgets, goals, and chat history while keeping your login account active.
            </p>
          </div>
        </div>
        <div className="grid sm:grid-cols-3 gap-3">
          <input
            type="password"
            value={wipePassword}
            onChange={(e) => setWipePassword(e.target.value)}
            placeholder="Confirm password"
            className="wealth-input rounded-xl px-3.5 py-2.5 text-sm"
            required
          />
          <input
            type="text"
            value={wipePhrase}
            onChange={(e) => setWipePhrase(e.target.value)}
            placeholder='Type "DELETE ALL MY DATA"'
            className="wealth-input rounded-xl px-3.5 py-2.5 text-sm"
            required
          />
          <button
            type="submit"
            className="px-4 py-2.5 rounded-xl bg-rose-600 hover:bg-rose-700 text-white text-sm font-semibold flex items-center justify-center gap-1.5 transition"
          >
            <Trash2 className="w-4 h-4" /> Clear Financial Records
          </button>
        </div>
        {wipeMsg && <p className="text-xs font-medium text-rose-600 dark:text-rose-400">{wipeMsg}</p>}
      </form>
    </div>
  );
};
