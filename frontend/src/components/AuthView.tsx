import React, { useState } from 'react';
import { ShieldCheck, Lock, Sparkles, ArrowRight, CheckCircle2, AlertCircle } from 'lucide-react';
import { api } from '../lib/api';
import { User } from '../types';

interface AuthViewProps {
  onSuccess: (user: User) => void;
}

export const AuthView: React.FC<AuthViewProps> = ({ onSuccess }) => {
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [currency, setCurrency] = useState('INR');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const pwChecks = [
    { label: '8+ characters', ok: password.length >= 8 },
    { label: 'Upper & lowercase', ok: /[A-Z]/.test(password) && /[a-z]/.test(password) },
    { label: 'Number', ok: /\d/.test(password) },
    { label: 'Special character', ok: /[^A-Za-z0-9]/.test(password) },
  ];

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const endpoint = mode === 'login' ? '/auth/login' : '/auth/register';
      const body =
        mode === 'login'
          ? { username, password }
          : { username, password, full_name: fullName || undefined, email: email || undefined, preferred_currency: currency };

      const res = await api.request(endpoint, {
        method: 'POST',
        body: JSON.stringify(body),
      });
      api.setTokens(res.access_token, res.refresh_token);
      onSuccess(res.user);
    } catch (err: any) {
      setError(err.message || 'Sign in failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#0E0F12] text-slate-100 flex">
      {/* Left Enterprise Brand Showcase */}
      <div className="hidden lg:flex lg:w-1/2 relative overflow-hidden p-12 flex-col justify-between border-r border-white/[0.07] bg-gradient-to-br from-[#12131A] via-[#0E0F12] to-[#171632]">
        <div className="absolute -top-28 -left-28 w-96 h-96 bg-indigo-500/15 rounded-full blur-3xl pointer-events-none" />
        <div className="absolute -bottom-32 right-0 w-96 h-96 bg-emerald-500/10 rounded-full blur-3xl pointer-events-none" />

        <div className="relative z-10 flex items-center gap-3">
          <div className="w-10 h-10 rounded-full bg-emerald-400/15 border border-emerald-400/30 flex items-center justify-center">
            <div className="w-5 h-5 rounded-full bg-emerald-400 flex items-center justify-center">
              <Sparkles className="w-3 h-3 text-slate-950" />
            </div>
          </div>
          <div>
            <span className="text-xl font-bold tracking-tight text-white">Aurelia</span>
            <span className="ml-2 text-xs font-medium text-slate-400">Personal Finance</span>
          </div>
        </div>

        <div className="relative z-10 space-y-6 max-w-lg">
          <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-white/[0.05] border border-white/[0.1] text-emerald-300 text-xs font-medium">
            <ShieldCheck className="w-3.5 h-3.5" />
            Private, Bank-Grade Personal Finance Workspace
          </div>
          <h1 className="text-4xl font-extrabold leading-tight tracking-tight text-white">
            Complete clarity over your cash flow, budgets, and savings goals.
          </h1>
          <p className="text-slate-400 text-base leading-relaxed">
            Track income and expenses across bank statements and UPI, monitor recurring commitments, receive proactive spending alerts, and get instant answers from your AI assistant.
          </p>

          <div className="grid grid-cols-2 gap-4 pt-3">
            {[
              { title: 'Real-Time AI Advisor', sub: 'Instant answers on your finances' },
              { title: 'Smart Spend Alerts', sub: 'Catch unusual charges early' },
              { title: 'Bank & UPI Sync Ready', sub: 'Automated payment tracking' },
              { title: 'Strict Data Privacy', sub: 'Isolated per-account security' },
            ].map((item) => (
              <div key={item.title} className="p-4 rounded-2xl bg-[#15161B] border border-white/[0.07]">
                <div className="text-sm font-semibold text-white">{item.title}</div>
                <div className="text-xs text-slate-400 mt-1">{item.sub}</div>
              </div>
            ))}
          </div>
        </div>

        <div className="relative z-10 text-xs text-slate-500 flex items-center gap-2">
          <Lock className="w-3.5 h-3.5 text-emerald-400" />
          End-to-End Protected Sessions • Encrypted Account Storage • Full Statement History
        </div>
      </div>

      {/* Right Sign-In / Sign-Up Card */}
      <div className="w-full lg:w-1/2 flex items-center justify-center p-6 sm:p-12">
        <div className="w-full max-w-md space-y-7">
          <div className="lg:hidden flex items-center gap-2.5 justify-center">
            <div className="w-9 h-9 rounded-full bg-emerald-400 flex items-center justify-center">
              <Sparkles className="w-4 h-4 text-slate-950" />
            </div>
            <span className="text-xl font-bold text-white">Aurelia</span>
          </div>

          <div className="rounded-[24px] border border-white/[0.08] bg-[#15161B] p-8 shadow-2xl">
            <div className="mb-6">
              <h2 className="text-xl font-bold text-white">
                {mode === 'login' ? 'Welcome back' : 'Create your account'}
              </h2>
              <p className="text-xs text-slate-400 mt-1">
                {mode === 'login'
                  ? 'Sign in to access your financial workspace.'
                  : 'Set up your private personal finance workspace in seconds.'}
              </p>
            </div>

            <div className="flex p-1 rounded-xl bg-[#0E0F12] border border-white/[0.06] mb-6">
              <button
                type="button"
                onClick={() => { setMode('login'); setError(''); }}
                className={`flex-1 py-2 text-sm font-semibold rounded-lg transition ${
                  mode === 'login' ? 'bg-white text-slate-950 shadow' : 'text-slate-400 hover:text-white'
                }`}
              >
                Sign In
              </button>
              <button
                type="button"
                onClick={() => { setMode('register'); setError(''); }}
                className={`flex-1 py-2 text-sm font-semibold rounded-lg transition ${
                  mode === 'register' ? 'bg-white text-slate-950 shadow' : 'text-slate-400 hover:text-white'
                }`}
              >
                Create Account
              </button>
            </div>

            {error && (
              <div className="mb-4 p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-300 text-xs flex items-center gap-2">
                <AlertCircle className="w-4 h-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              {mode === 'register' && (
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-medium text-slate-400 mb-1.5">Full Name</label>
                    <input
                      className="w-full rounded-xl border border-white/[0.09] bg-[#1B1D24] px-3.5 py-2.5 text-sm text-white placeholder:text-slate-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/40"
                      placeholder="Alex Verma"
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-400 mb-1.5">Currency</label>
                    <select
                      className="w-full rounded-xl border border-white/[0.09] bg-[#1B1D24] px-3.5 py-2.5 text-sm text-white focus:outline-none focus:ring-2 focus:ring-indigo-500/40"
                      value={currency}
                      onChange={(e) => setCurrency(e.target.value)}
                    >
                      <option value="INR">INR (₹)</option>
                      <option value="USD">USD ($)</option>
                      <option value="EUR">EUR (€)</option>
                      <option value="GBP">GBP (£)</option>
                    </select>
                  </div>
                </div>
              )}

              <div>
                <label className="block text-xs font-medium text-slate-400 mb-1.5">Username</label>
                <input
                  className="w-full rounded-xl border border-white/[0.09] bg-[#1B1D24] px-3.5 py-2.5 text-sm text-white placeholder:text-slate-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/40"
                  placeholder="Enter username"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  required
                  autoComplete="username"
                />
              </div>

              {mode === 'register' && (
                <div>
                  <label className="block text-xs font-medium text-slate-400 mb-1.5">Email (Optional)</label>
                  <input
                    type="email"
                    className="w-full rounded-xl border border-white/[0.09] bg-[#1B1D24] px-3.5 py-2.5 text-sm text-white placeholder:text-slate-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/40"
                    placeholder="you@example.com"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                  />
                </div>
              )}

              <div>
                <label className="block text-xs font-medium text-slate-400 mb-1.5">Password</label>
                <input
                  type="password"
                  className="w-full rounded-xl border border-white/[0.09] bg-[#1B1D24] px-3.5 py-2.5 text-sm text-white placeholder:text-slate-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/40"
                  placeholder="••••••••••••"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                />
              </div>

              {mode === 'register' && (
                <div className="grid grid-cols-2 gap-1.5 pt-1">
                  {pwChecks.map((c) => (
                    <div key={c.label} className={`flex items-center gap-1.5 text-[11px] ${c.ok ? 'text-emerald-400' : 'text-slate-500'}`}>
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      {c.label}
                    </div>
                  ))}
                </div>
              )}

              <button
                type="submit"
                disabled={loading}
                className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-white hover:bg-slate-100 text-slate-950 font-semibold py-3 text-sm transition disabled:opacity-50 mt-2"
              >
                {loading ? 'Signing in...' : mode === 'login' ? 'Sign In' : 'Create Account'}
                <ArrowRight className="w-4 h-4" />
              </button>
            </form>
          </div>
        </div>
      </div>
    </div>
  );
};
