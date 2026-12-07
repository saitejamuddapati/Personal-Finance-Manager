import React, { useEffect, useState } from 'react';
import { Menu, Sun, Moon, Bell, MessageSquare } from 'lucide-react';
import { api } from './lib/api';
import { NavTab, User } from './types';
import { AuthView } from './components/AuthView';
import { Sidebar, NAV_ITEMS } from './components/Sidebar';
import { QuickAddBar } from './components/QuickAddBar';
import { DashboardPage } from './pages/DashboardPage';
import { TransactionsPage } from './pages/TransactionsPage';
import { AnalyticsPage } from './pages/AnalyticsPage';
import { BudgetsPage } from './pages/BudgetsPage';
import { SubscriptionsPage } from './pages/SubscriptionsPage';
import { AnomaliesPage } from './pages/AnomaliesPage';
import { WealthGoalsPage } from './pages/WealthGoalsPage';
import { AIAssistantPage } from './pages/AIAssistantPage';
import { ReportsSecurityPage } from './pages/ReportsSecurityPage';

export function App() {
  const [user, setUser] = useState<User | null>(null);
  const [booting, setBooting] = useState(true);
  const [activeTab, setActiveTab] = useState<NavTab>('dashboard');
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [darkMode, setDarkMode] = useState(true);
  const [refreshTick, setRefreshTick] = useState(0);
  const [backendConnected, setBackendConnected] = useState(true);
  const [summary, setSummary] = useState({ total_spending: 0, total_income: 0, net_flow: 0, savings_rate: 0 });

  useEffect(() => {
    document.documentElement.classList.toggle('dark', darkMode);
  }, [darkMode]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setSidebarOpen(false);
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, []);

  useEffect(() => {
    api.setAuthFailureHandler(() => {
      setUser(null);
    });
    if (!api.hasSession()) {
      setBooting(false);
      return;
    }
    api
      .request<User>('/auth/me')
      .then((u) => setUser(u))
      .catch(() => {
        api.clearTokens();
        setUser(null);
      })
      .finally(() => setBooting(false));
  }, []);

  const refreshPulse = () => {
    if (!user) return;
    api
      .request('/analytics/overview')
      .then((ov) => {
        if (ov?.summary) setSummary(ov.summary);
        setBackendConnected(true);
      })
      .catch(() => {
        setBackendConnected(false);
      });
  };

  useEffect(() => {
    if (user) refreshPulse();
  }, [user, refreshTick]);

  const handleLogout = async () => {
    try {
      await api.request('/auth/logout', { method: 'POST' });
    } catch {
      /* ignore */
    }
    api.clearTokens();
    setUser(null);
  };

  if (booting) {
    return (
      <div className="min-h-screen bg-[#F4F5F7] dark:bg-[#0E0F12] flex items-center justify-center text-emerald-600 dark:text-emerald-400 font-semibold">
        Loading your workspace...
      </div>
    );
  }

  if (!user) {
    return <AuthView onSuccess={(u) => setUser(u)} />;
  }

  const currency = user.preferred_currency || 'INR';
  const triggerRefresh = () => setRefreshTick((t) => t + 1);
  const activeMeta = NAV_ITEMS.find((n) => n.id === activeTab) || NAV_ITEMS[0];
  const ActiveIcon = activeMeta.icon;

  return (
    <div className="min-h-screen bg-[#F4F5F7] dark:bg-[#0E0F12] text-slate-900 dark:text-slate-100 flex flex-col">
      <Sidebar
        open={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
        activeTab={activeTab}
        onSelect={setActiveTab}
        user={user}
        summary={summary}
        darkMode={darkMode}
        onToggleTheme={() => setDarkMode((d) => !d)}
        onLogout={handleLogout}
      />

      {/* Top Enterprise Bar */}
      <header className="sticky top-0 z-20 border-b border-slate-200/80 dark:border-white/[0.06] bg-white/90 dark:bg-[#0E0F12]/90 backdrop-blur-xl px-4 sm:px-6 py-3 flex items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <button
            onClick={() => setSidebarOpen((v) => !v)}
            aria-label="Open Navigation Menu"
            className="inline-flex items-center gap-2 rounded-full border border-slate-200 dark:border-white/[0.08] bg-white dark:bg-[#15161B] hover:border-indigo-500/40 px-3.5 py-2 text-sm font-semibold text-slate-800 dark:text-slate-100 shadow-sm transition"
          >
            <Menu className="w-4 h-4 text-emerald-500" />
            <ActiveIcon className="w-4 h-4 text-slate-500 dark:text-slate-400 hidden sm:inline" />
            <span>{activeMeta.label}</span>
          </button>
        </div>

        <QuickAddBar onAdded={triggerRefresh} />

        <div className="flex items-center gap-2">
          <div className="hidden lg:flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400 mr-2">
            <span className={`w-2 h-2 rounded-full ${backendConnected ? 'bg-emerald-400' : 'bg-rose-500'}`} />
            <span>{backendConnected ? `Live sync • ${currency}` : 'API Reconnecting'}</span>
          </div>
          <button
            onClick={() => setActiveTab('assistant')}
            title="AI Assistant"
            className="w-9 h-9 rounded-full border border-slate-200 dark:border-white/[0.08] bg-white dark:bg-[#15161B] flex items-center justify-center text-slate-600 dark:text-slate-300 hover:text-indigo-500 transition"
          >
            <MessageSquare className="w-4 h-4" />
          </button>
          <button
            onClick={() => setActiveTab('anomalies')}
            title="Spending Alerts"
            className="relative w-9 h-9 rounded-full border border-slate-200 dark:border-white/[0.08] bg-white dark:bg-[#15161B] flex items-center justify-center text-slate-600 dark:text-slate-300 hover:text-amber-500 transition"
          >
            <Bell className="w-4 h-4" />
            <span className="absolute top-1.5 right-2 w-1.5 h-1.5 rounded-full bg-emerald-400" />
          </button>
          <button
            onClick={() => setDarkMode((d) => !d)}
            title="Toggle Light / Dark Theme"
            className="w-9 h-9 rounded-full border border-slate-200 dark:border-white/[0.08] bg-white dark:bg-[#15161B] flex items-center justify-center text-slate-600 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white transition"
          >
            {darkMode ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
          </button>
        </div>
      </header>

      <main className="p-4 sm:p-6 max-w-7xl w-full mx-auto flex-1">
        {activeTab === 'dashboard' && (
          <DashboardPage
            user={user}
            currency={currency}
            refreshTick={refreshTick}
            onNavigate={setActiveTab}
            onDataChanged={triggerRefresh}
          />
        )}
        {activeTab === 'transactions' && (
          <TransactionsPage currency={currency} refreshTick={refreshTick} onDataChanged={triggerRefresh} />
        )}
        {activeTab === 'analytics' && <AnalyticsPage currency={currency} refreshTick={refreshTick} />}
        {activeTab === 'budgets' && (
          <BudgetsPage currency={currency} refreshTick={refreshTick} onDataChanged={triggerRefresh} />
        )}
        {activeTab === 'subscriptions' && (
          <SubscriptionsPage currency={currency} refreshTick={refreshTick} onDataChanged={triggerRefresh} />
        )}
        {activeTab === 'anomalies' && <AnomaliesPage currency={currency} refreshTick={refreshTick} />}
        {activeTab === 'wealth' && (
          <WealthGoalsPage currency={currency} refreshTick={refreshTick} onDataChanged={triggerRefresh} />
        )}
        {activeTab === 'assistant' && <AIAssistantPage />}
        {activeTab === 'reports' && (
          <ReportsSecurityPage
            currency={currency}
            refreshTick={refreshTick}
            onDataChanged={triggerRefresh}
            onLogoutAll={() => {
              api.clearTokens();
              setUser(null);
            }}
          />
        )}
      </main>
    </div>
  );
}

export default App;
