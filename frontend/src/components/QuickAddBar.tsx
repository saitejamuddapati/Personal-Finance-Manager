import React, { useState } from 'react';
import { Search, Sparkles, Check } from 'lucide-react';
import { api } from '../lib/api';

interface QuickAddBarProps {
  onAdded: () => void;
}

export const QuickAddBar: React.FC<QuickAddBarProps> = ({ onAdded }) => {
  const [text, setText] = useState('');
  const [loading, setLoading] = useState(false);
  const [flash, setFlash] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const cleaned = text.trim();
    if (cleaned.length < 2 || loading) return;
    setLoading(true);
    setFlash(null);
    try {
      const res = await api.request('/transactions/nl', {
        method: 'POST',
        body: JSON.stringify({ text: cleaned, save: true }),
      });
      setText('');
      setFlash(`Added ${res.transaction.merchant || res.transaction.description} (${res.transaction.category})`);
      onAdded();
      setTimeout(() => setFlash(null), 3500);
    } catch (err: any) {
      setFlash(`Error: ${err.message}`);
    } finally {
      setLoading(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="relative flex-1 max-w-md">
      <div className="flex items-center gap-2 rounded-full border border-slate-200 dark:border-white/[0.08] bg-slate-100/80 dark:bg-[#1B1D24] px-3.5 py-1.5 focus-within:ring-2 focus-within:ring-indigo-500/40">
        <Search className="w-4 h-4 text-slate-400 shrink-0" />
        <input
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder='Quick add: "zomato 450 upi" or "salary 95000"'
          className="w-full bg-transparent text-xs sm:text-sm text-slate-900 dark:text-slate-100 placeholder:text-slate-500 focus:outline-none"
        />
        <button
          type="submit"
          disabled={loading || !text.trim()}
          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-slate-900 dark:bg-white hover:opacity-90 text-white dark:text-slate-950 text-xs font-semibold disabled:opacity-40 transition shrink-0"
        >
          <Sparkles className="w-3 h-3" />
          {loading ? 'Saving...' : 'Add'}
        </button>
      </div>
      {flash && (
        <div className="absolute left-0 top-11 z-30 px-3 py-1.5 rounded-xl bg-white dark:bg-[#1B1D24] border border-emerald-500/40 text-emerald-700 dark:text-emerald-300 text-xs flex items-center gap-1.5 shadow-lg">
          <Check className="w-3.5 h-3.5" />
          {flash}
        </div>
      )}
    </form>
  );
};
