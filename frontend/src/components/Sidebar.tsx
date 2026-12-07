import React from 'react';
import {
  LayoutDashboard,
  ArrowLeftRight,
  TrendingUp,
  PieChart,
  Repeat,
  ShieldAlert,
  Landmark,
  Bot,
  ShieldCheck,
  Sparkles,
  LogOut,
  Sun,
  Moon,
  ChevronLeft,
} from 'lucide-react';
import { NavTab, User } from '../types';
import { formatMoney } from '../lib/format';

interface SidebarProps {
  open: boolean;
  onClose: () => void;
  activeTab: NavTab;
  onSelect: (tab: NavTab) => void;
  user: User;
  summary: { total_spending: number; total_income: number; net_flow: number; savings_rate?: number };
  darkMode: boolean;
  onToggleTheme: () => void;
  onLogout: () => void;
}

export const NAV_ITEMS: { id: NavTab; label: string; icon: React.ComponentType<any>; badge?: string }[] = [
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { id: 'analytics', label: 'Cashflow & Trends', icon: TrendingUp },
  { id: 'transactions', label: 'Transactions', icon: ArrowLeftRight },
  { id: 'budgets', label: 'Budgets', icon: PieChart },
  { id: 'subscriptions', label: 'Subscriptions', icon: Repeat },
  { id: 'anomalies', label: 'Spending Alerts', icon: ShieldAlert },
  { id: 'wealth', label: 'Goals & Accounts', icon: Landmark },
  { id: 'assistant', label: 'AI Assistant', icon: Bot, badge: 'AI' },
  { id: 'reports', label: 'Reports & Security', icon: ShieldCheck },
];

export const Sidebar: React.FC<SidebarProps> = ({
  open,
  onClose,
  activeTab,
  onSelect,
  user,
  summary,
  darkMode,
  onToggleTheme,
  onLogout,
}) => {
  const currency = user.preferred_currency || 'INR';
  const savingsRate = Math.max(0, Math.min(100, Math.round(summary.savings_rate || 0)));

  return (
    <>
      {open && (
        <div
          onClick={onClose}
          className="fixed inset-0 z-40 bg-black/50 backdrop-blur-xs transition-opacity"
        />
      )}

      <aside
        className={`fixed top-0 left-0 z-50 h-screen w-72 border-r border-slate-200 dark:border-white/[0.07] bg-white dark:bg-[#131419] shadow-2xl flex flex-col justify-between transition-transform duration-200 ease-out ${
          open ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="p-5 space-y-6 overflow-y-auto">
          {/* Brand + Collapse Button */}
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div className="w-8 h-8 rounded-full bg-emerald-400/20 flex items-center justify-center">
                <div className="w-4 h-4 rounded-full bg-emerald-400 flex items-center justify-center">
                  <Sparkles className="w-2.5 h-2.5 text-slate-950" />
                </div>
              </div>
              <span className="text-base font-bold tracking-tight text-slate-900 dark:text-white">
                AURELIA
              </span>
            </div>
            <div className="flex items-center gap-1.5">
              <button
                onClick={onToggleTheme}
                title="Toggle Light / Dark Theme"
                className="w-8 h-8 rounded-full border border-slate-200 dark:border-white/[0.08] flex items-center justify-center text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-white/[0.06] transition"
              >
                {darkMode ? <Sun className="w-3.5 h-3.5" /> : <Moon className="w-3.5 h-3.5" />}
              </button>
              <button
                onClick={onClose}
                title="Close Panel"
                className="w-8 h-8 rounded-full border border-slate-200 dark:border-white/[0.08] bg-slate-100 dark:bg-[#1C1E26] flex items-center justify-center text-slate-600 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white transition"
              >
                <ChevronLeft className="w-4 h-4" />
              </button>
            </div>
          </div>

          {/* Navigation */}
          <nav className="space-y-1">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const active = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => {
                    onSelect(item.id);
                    onClose();
                  }}
                  className={`w-full flex items-center justify-between px-3 py-2.5 rounded-full text-sm font-medium transition-all ${
                    active
                      ? 'bg-slate-900 text-white dark:bg-white dark:text-slate-950 shadow-sm font-semibold'
                      : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-white/[0.05] hover:text-slate-900 dark:hover:text-white'
                  }`}
                >
                  <span className="flex items-center gap-3">
                    <span className={`w-7 h-7 rounded-full flex items-center justify-center ${
                      active
                        ? 'bg-white/15 dark:bg-slate-950/10'
                        : 'bg-slate-100 dark:bg-white/[0.05]'
                    }`}>
                      <Icon className="w-3.5 h-3.5" />
                    </span>
                    {item.label}
                  </span>
                  {item.badge && (
                    <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                      active
                        ? 'bg-indigo-500 text-white'
                        : 'bg-indigo-500/15 text-indigo-600 dark:text-indigo-300'
                    }`}>
                      {item.badge}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>

          {/* Reference-style Savings / Ledger Ring Card */}
          <div className="p-4 rounded-2xl bg-slate-100 dark:bg-[#1B1D24] border border-slate-200 dark:border-white/[0.06] space-y-3">
            <div className="flex items-center gap-3">
              <div className="relative w-10 h-10 rounded-full border-[3px] border-emerald-500/25 flex items-center justify-center shrink-0">
                <span className="text-[11px] font-bold text-emerald-600 dark:text-emerald-400 tabular-nums">
                  {savingsRate}%
                </span>
              </div>
              <div className="min-w-0">
                <div className="text-xs font-bold text-slate-900 dark:text-white truncate">
                  {formatMoney(summary.net_flow, currency)}
                </div>
                <div className="text-[11px] text-slate-500 dark:text-slate-400">Net savings retained</div>
              </div>
            </div>
            <div className="flex justify-between text-[11px] pt-2 border-t border-slate-200 dark:border-white/[0.06] font-mono tabular-nums">
              <span className="text-emerald-600 dark:text-emerald-400">+{formatMoney(summary.total_income, currency)}</span>
              <span className="text-rose-600 dark:text-rose-400">-{formatMoney(summary.total_spending, currency)}</span>
            </div>
          </div>
        </div>

        {/* User Profile Footer */}
        <div className="p-4 border-t border-slate-200 dark:border-white/[0.06] flex items-center justify-between gap-2">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="w-8 h-8 rounded-full bg-indigo-500/20 text-indigo-600 dark:text-indigo-300 flex items-center justify-center text-xs font-bold shrink-0">
              {(user.full_name || user.username).slice(0, 2).toUpperCase()}
            </div>
            <div className="min-w-0">
              <div className="text-sm font-semibold text-slate-900 dark:text-white truncate">
                {user.full_name || user.username}
              </div>
              <div className="text-xs text-slate-500 dark:text-slate-400 truncate">@{user.username}</div>
            </div>
          </div>
          <button
            onClick={onLogout}
            title="Sign Out"
            className="p-2 rounded-xl text-slate-500 dark:text-slate-400 hover:text-rose-600 dark:hover:text-rose-400 hover:bg-rose-500/10 transition"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </aside>
    </>
  );
};
