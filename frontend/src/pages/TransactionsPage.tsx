import React, { useEffect, useState, useRef } from 'react';
import {
  Search,
  Upload,
  Download,
  Plus,
  Trash2,
  Edit3,
  History,
  X,
  Check,
  Sparkles,
  Database,
} from 'lucide-react';
import { api } from '../lib/api';
import { formatMoney } from '../lib/format';
import { Transaction } from '../types';

interface TransactionsPageProps {
  currency: string;
  refreshTick: number;
  onDataChanged: () => void;
}

const DEFAULT_CATEGORIES = [
  'Food',
  'Shopping',
  'Housing',
  'Transportation',
  'Bills & Utilities',
  'Subscriptions',
  'Entertainment',
  'Healthcare',
  'Health & Fitness',
  'Education',
  'Travel',
  'Income',
  'Transfer',
  'Other',
];

export const TransactionsPage: React.FC<TransactionsPageProps> = ({
  currency,
  refreshTick,
  onDataChanged,
}) => {
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [categories, setCategories] = useState<string[]>(DEFAULT_CATEGORIES);
  const [search, setSearch] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('');
  const [typeFilter, setTypeFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [statusMsg, setStatusMsg] = useState('');
  const [showAdd, setShowAdd] = useState(false);

  // Manual form
  const [txDate, setTxDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [txDesc, setTxDesc] = useState('');
  const [txMerchant, setTxMerchant] = useState('');
  const [txAmount, setTxAmount] = useState('');
  const [txType, setTxType] = useState<'debit' | 'credit' | 'transfer'>('debit');
  const [txCategory, setTxCategory] = useState('Food');
  const [txRail, setTxRail] = useState('UPI');

  // Inline edit + history modal
  const [editingHash, setEditingHash] = useState<string | null>(null);
  const [editCat, setEditCat] = useState('');
  const [editDesc, setEditDesc] = useState('');
  const [historyTx, setHistoryTx] = useState<string | null>(null);
  const [versions, setVersions] = useState<any[]>([]);

  const fileInputRef = useRef<HTMLInputElement>(null);

  const fetchData = () => {
    setLoading(true);
    const params = new URLSearchParams({ limit: '250' });
    if (search.trim()) params.set('search', search.trim());
    if (categoryFilter) params.set('category', categoryFilter);
    if (typeFilter) params.set('transaction_type', typeFilter);

    Promise.all([
      api.request<{ transactions: Transaction[] }>(`/transactions?${params.toString()}`),
      api.request<{ categories: string[] }>('/transactions/categories'),
    ])
      .then(([txRes, catRes]) => {
        setTransactions(txRes.transactions || []);
        const merged = Array.from(new Set([...DEFAULT_CATEGORIES, ...(catRes.categories || [])]));
        setCategories(merged);
      })
      .catch((err: any) => setStatusMsg(err?.message || 'Unable to load transactions.'))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    fetchData();
  }, [refreshTick, categoryFilter, typeFilter]);

  const handleUploadFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setStatusMsg('Importing statement...');
    try {
      const form = new FormData();
      form.append('file', file);
      const res = await api.request<{ processed_count: number; error_count: number }>(
        '/transactions/upload',
        { method: 'POST', body: form },
      );
      setStatusMsg(`Imported ${res.processed_count} transactions successfully.`);
      onDataChanged();
      fetchData();
    } catch (err: any) {
      setStatusMsg(err?.message || 'Could not import statement.');
    } finally {
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  const handleLoadSample = async () => {
    setStatusMsg('Loading sample statement...');
    try {
      const res = await api.request<{ processed_count: number }>('/transactions/load-sample', {
        method: 'POST',
      });
      setStatusMsg(`Loaded ${res.processed_count} sample transactions.`);
      onDataChanged();
      fetchData();
    } catch (err: any) {
      setStatusMsg(err?.message || 'Unable to load sample data.');
    }
  };

  const handleAddManual = async (e: React.FormEvent) => {
    e.preventDefault();
    const amt = parseFloat(txAmount);
    if (!txDesc.trim() || isNaN(amt) || amt <= 0) return;
    try {
      await api.request('/transactions', {
        method: 'POST',
        body: JSON.stringify({
          date: txDate,
          description: txDesc.trim(),
          merchant: txMerchant.trim() || undefined,
          amount: amt,
          transaction_type: txType,
          category: txCategory,
          payment_rail: txRail,
          currency,
        }),
      });
      setTxDesc('');
      setTxMerchant('');
      setTxAmount('');
      setShowAdd(false);
      setStatusMsg('Transaction added.');
      onDataChanged();
      fetchData();
    } catch (err: any) {
      setStatusMsg(err?.message || 'Could not add transaction.');
    }
  };

  const handleSaveEdit = async (hash: string) => {
    try {
      await api.request(`/transactions/${hash}`, {
        method: 'PATCH',
        body: JSON.stringify({ category: editCat, description: editDesc, reason: 'Manual category/detail edit' }),
      });
      setEditingHash(null);
      setStatusMsg('Transaction updated.');
      onDataChanged();
      fetchData();
    } catch (err: any) {
      setStatusMsg(err?.message || 'Update failed.');
    }
  };

  const handleDelete = async (hash: string) => {
    try {
      await api.request(`/transactions/${hash}`, { method: 'DELETE' });
      setStatusMsg('Transaction removed.');
      onDataChanged();
      fetchData();
    } catch (err: any) {
      setStatusMsg(err?.message || 'Could not remove transaction.');
    }
  };

  const openHistory = async (hash: string) => {
    setHistoryTx(hash);
    try {
      const res = await api.request<{ versions: any[] }>(`/transactions/${hash}/versions`);
      setVersions(res.versions || []);
    } catch {
      setVersions([]);
    }
  };

  const totalOutflow = transactions.filter((t) => t.transaction_type === 'debit').reduce((s, t) => s + t.amount, 0);
  const totalInflow = transactions.filter((t) => t.transaction_type === 'credit').reduce((s, t) => s + t.amount, 0);

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white tracking-tight">
            Transactions & Statements
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
            Import bank statements, search activity, edit categories, and export CSV records
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <input
            ref={fileInputRef}
            type="file"
            accept=".csv,.xlsx,.xls"
            onChange={handleUploadFile}
            className="hidden"
          />
          <button
            onClick={() => fileInputRef.current?.click()}
            className="wealth-btn-secondary text-xs flex items-center gap-1.5"
          >
            <Upload className="w-3.5 h-3.5" /> Import Statement
          </button>
          <button onClick={handleLoadSample} className="wealth-btn-secondary text-xs flex items-center gap-1.5">
            <Database className="w-3.5 h-3.5" /> Sample Ledger
          </button>
          <button
            onClick={() => api.downloadBlob('/transactions/export/csv', 'transactions_export.csv')}
            className="wealth-btn-secondary text-xs flex items-center gap-1.5"
          >
            <Download className="w-3.5 h-3.5" /> Export CSV
          </button>
          <button
            onClick={() => setShowAdd((v) => !v)}
            className="wealth-btn-primary text-xs flex items-center gap-1.5"
          >
            <Plus className="w-3.5 h-3.5" /> Add Entry
          </button>
        </div>
      </div>

      {statusMsg && (
        <div className="wealth-card px-4 py-3 flex items-center justify-between text-xs font-medium text-indigo-700 dark:text-indigo-300 border-indigo-500/20">
          <span className="flex items-center gap-2">
            <Sparkles className="w-3.5 h-3.5" /> {statusMsg}
          </span>
          <button onClick={() => setStatusMsg('')} className="text-slate-400 hover:text-slate-600 dark:hover:text-white">
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      )}

      {/* Manual Entry Card */}
      {showAdd && (
        <form onSubmit={handleAddManual} className="wealth-card p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold text-slate-900 dark:text-white">Record New Transaction</h2>
            <button type="button" onClick={() => setShowAdd(false)} className="text-slate-400 hover:text-slate-600">
              <X className="w-4 h-4" />
            </button>
          </div>
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <input
              type="date"
              value={txDate}
              onChange={(e) => setTxDate(e.target.value)}
              className="wealth-input rounded-xl px-3.5 py-2.5 text-sm"
              required
            />
            <input
              type="text"
              placeholder="Description (e.g. Grocery run)"
              value={txDesc}
              onChange={(e) => setTxDesc(e.target.value)}
              className="wealth-input rounded-xl px-3.5 py-2.5 text-sm"
              required
            />
            <input
              type="text"
              placeholder="Merchant (optional)"
              value={txMerchant}
              onChange={(e) => setTxMerchant(e.target.value)}
              className="wealth-input rounded-xl px-3.5 py-2.5 text-sm"
            />
            <input
              type="number"
              step="0.01"
              min="0.01"
              placeholder={`Amount (${currency})`}
              value={txAmount}
              onChange={(e) => setTxAmount(e.target.value)}
              className="wealth-input rounded-xl px-3.5 py-2.5 text-sm"
              required
            />
            <select
              value={txType}
              onChange={(e) => setTxType(e.target.value as any)}
              className="wealth-input rounded-xl px-3.5 py-2.5 text-sm"
            >
              <option value="debit">Expense (Debit)</option>
              <option value="credit">Income (Credit)</option>
              <option value="transfer">Transfer</option>
            </select>
            <select
              value={txCategory}
              onChange={(e) => setTxCategory(e.target.value)}
              className="wealth-input rounded-xl px-3.5 py-2.5 text-sm"
            >
              {categories.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
            <select
              value={txRail}
              onChange={(e) => setTxRail(e.target.value)}
              className="wealth-input rounded-xl px-3.5 py-2.5 text-sm"
            >
              <option value="UPI">UPI</option>
              <option value="CARD">Card</option>
              <option value="NETBANKING">Bank Transfer</option>
              <option value="CASH">Cash</option>
              <option value="OTHER">Other</option>
            </select>
            <button type="submit" className="wealth-btn-accent text-sm py-2.5">
              Save Transaction
            </button>
          </div>
        </form>
      )}

      {/* Filter & Totals Strip */}
      <div className="wealth-card p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2.5 flex-1 min-w-[260px]">
          <div className="relative flex-1 min-w-[200px] max-w-xs">
            <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && fetchData()}
              placeholder="Search merchant or description..."
              className="wealth-input w-full rounded-full pl-9 pr-4 py-2 text-xs"
            />
          </div>
          <select
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="wealth-input rounded-full px-3.5 py-2 text-xs"
          >
            <option value="">All Categories</option>
            {categories.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
          <select
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
            className="wealth-input rounded-full px-3.5 py-2 text-xs"
          >
            <option value="">All Types</option>
            <option value="debit">Expenses Only</option>
            <option value="credit">Income Only</option>
            <option value="transfer">Transfers</option>
          </select>
          <button onClick={fetchData} className="wealth-btn-secondary text-xs py-2 px-3.5">
            Apply
          </button>
        </div>

        <div className="flex items-center gap-4 text-xs">
          <span className="text-slate-500 dark:text-slate-400">
            Showing <strong className="text-slate-900 dark:text-white">{transactions.length}</strong>
          </span>
          <span className="text-emerald-600 dark:text-emerald-400 font-semibold tabular-nums">
            +{formatMoney(totalInflow, currency)}
          </span>
          <span className="text-rose-600 dark:text-rose-400 font-semibold tabular-nums">
            -{formatMoney(totalOutflow, currency)}
          </span>
        </div>
      </div>

      {/* Ledger Table */}
      <div className="wealth-card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-slate-200 dark:border-white/[0.06] text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400 bg-slate-50/70 dark:bg-[#1B1D24]/70">
                <th className="py-3.5 px-4">Date</th>
                <th className="py-3.5 px-4">Merchant & Description</th>
                <th className="py-3.5 px-4">Category</th>
                <th className="py-3.5 px-4">Method</th>
                <th className="py-3.5 px-4 text-right">Amount</th>
                <th className="py-3.5 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200/70 dark:divide-white/[0.05] text-sm">
              {loading ? (
                <tr>
                  <td colSpan={6} className="py-12 text-center text-slate-400 text-xs">
                    Loading transactions...
                  </td>
                </tr>
              ) : transactions.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-12 text-center text-slate-500 dark:text-slate-400 text-sm">
                    No transactions found. Import a statement or click Sample Ledger to get started.
                  </td>
                </tr>
              ) : (
                transactions.map((t) => {
                  const isEditing = editingHash === t.transaction_hash;
                  return (
                    <tr
                      key={t.transaction_hash}
                      className="hover:bg-slate-50 dark:hover:bg-white/[0.02] transition"
                    >
                      <td className="py-3 px-4 text-xs text-slate-500 dark:text-slate-400 whitespace-nowrap tabular-nums">
                        {t.date}
                      </td>
                      <td className="py-3 px-4 max-w-xs">
                        {isEditing ? (
                          <input
                            type="text"
                            value={editDesc}
                            onChange={(e) => setEditDesc(e.target.value)}
                            className="wealth-input w-full rounded-lg px-2.5 py-1 text-xs"
                          />
                        ) : (
                          <div>
                            <div className="font-semibold text-slate-900 dark:text-white truncate">
                              {t.merchant || t.description}
                            </div>
                            {t.merchant && t.merchant !== t.description && (
                              <div className="text-[11px] text-slate-500 dark:text-slate-400 truncate">
                                {t.description}
                              </div>
                            )}
                          </div>
                        )}
                      </td>
                      <td className="py-3 px-4">
                        {isEditing ? (
                          <select
                            value={editCat}
                            onChange={(e) => setEditCat(e.target.value)}
                            className="wealth-input rounded-lg px-2 py-1 text-xs"
                          >
                            {categories.map((c) => (
                              <option key={c} value={c}>
                                {c}
                              </option>
                            ))}
                          </select>
                        ) : (
                          <span className="inline-flex px-2.5 py-1 rounded-full text-[11px] font-medium bg-slate-100 dark:bg-[#1B1D24] text-slate-700 dark:text-slate-300 border border-slate-200 dark:border-white/[0.06]">
                            {t.category || 'Other'}
                          </span>
                        )}
                      </td>
                      <td className="py-3 px-4 text-xs text-slate-500 dark:text-slate-400">
                        {t.payment_rail || 'OTHER'}
                      </td>
                      <td
                        className={`py-3 px-4 text-right font-bold tabular-nums whitespace-nowrap ${
                          t.transaction_type === 'credit'
                            ? 'text-emerald-600 dark:text-emerald-400'
                            : 'text-slate-900 dark:text-white'
                        }`}
                      >
                        {t.transaction_type === 'credit' ? '+' : '-'}
                        {formatMoney(t.amount, t.currency || currency)}
                      </td>
                      <td className="py-3 px-4 text-right whitespace-nowrap">
                        {isEditing ? (
                          <div className="inline-flex items-center gap-1.5">
                            <button
                              onClick={() => handleSaveEdit(t.transaction_hash)}
                              className="p-1.5 rounded-lg bg-emerald-500/15 text-emerald-600 dark:text-emerald-400"
                              title="Save"
                            >
                              <Check className="w-3.5 h-3.5" />
                            </button>
                            <button
                              onClick={() => setEditingHash(null)}
                              className="p-1.5 rounded-lg bg-slate-200 dark:bg-white/[0.06] text-slate-600 dark:text-slate-300"
                              title="Cancel"
                            >
                              <X className="w-3.5 h-3.5" />
                            </button>
                          </div>
                        ) : (
                          <div className="inline-flex items-center gap-1">
                            <button
                              onClick={() => {
                                setEditingHash(t.transaction_hash);
                                setEditCat(t.category || 'Other');
                                setEditDesc(t.description);
                              }}
                              className="p-1.5 rounded-lg text-slate-400 hover:text-indigo-500 hover:bg-indigo-500/10 transition"
                              title="Edit"
                            >
                              <Edit3 className="w-3.5 h-3.5" />
                            </button>
                            <button
                              onClick={() => openHistory(t.transaction_hash)}
                              className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 dark:hover:text-white hover:bg-slate-200/70 dark:hover:bg-white/[0.06] transition"
                              title="Edit History"
                            >
                              <History className="w-3.5 h-3.5" />
                            </button>
                            <button
                              onClick={() => handleDelete(t.transaction_hash)}
                              className="p-1.5 rounded-lg text-slate-400 hover:text-rose-500 hover:bg-rose-500/10 transition"
                              title="Delete"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          </div>
                        )}
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Entry Edit History Drawer/Modal */}
      {historyTx && (
        <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="wealth-card max-w-md w-full p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-bold text-slate-900 dark:text-white">Entry Change History</h3>
              <button onClick={() => setHistoryTx(null)} className="text-slate-400 hover:text-slate-600 dark:hover:text-white">
                <X className="w-4 h-4" />
              </button>
            </div>
            {versions.length === 0 ? (
              <p className="text-xs text-slate-500 dark:text-slate-400 py-4">
                No modifications recorded since this transaction was imported.
              </p>
            ) : (
              <div className="space-y-2.5 max-h-64 overflow-y-auto">
                {versions.map((v, i) => (
                  <div
                    key={v.version_id || i}
                    className="p-3 rounded-xl bg-slate-100 dark:bg-[#1B1D24] border border-slate-200 dark:border-white/[0.06] text-xs"
                  >
                    <div className="font-semibold text-slate-900 dark:text-white">
                      Revision {v.version_number} • {v.category || 'Other'}
                    </div>
                    <div className="text-slate-500 dark:text-slate-400 mt-0.5">{v.change_reason || 'Updated'}</div>
                    <div className="text-[11px] text-slate-400 mt-1">{v.updated_at}</div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
