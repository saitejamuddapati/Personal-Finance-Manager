import React from 'react';
import { formatMoney } from '../lib/format';

interface ChartTooltipProps {
  active?: boolean;
  payload?: any[];
  label?: string;
  currency?: string;
}

export const ChartTooltip: React.FC<ChartTooltipProps> = ({
  active,
  payload,
  label,
  currency = 'INR',
}) => {
  if (!active || !payload || payload.length === 0) return null;

  return (
    <div className="rounded-xl border border-slate-200 dark:border-slate-700 bg-white/95 dark:bg-[#0D1422]/95 px-3.5 py-2.5 shadow-xl backdrop-blur-md text-xs">
      {label && (
        <div className="font-semibold text-slate-600 dark:text-slate-300 mb-1.5 border-b border-slate-200/70 dark:border-slate-700/70 pb-1">
          {label}
        </div>
      )}
      <div className="space-y-1">
        {payload.map((entry, idx) => {
          const name = entry.name || entry.payload?.category || entry.payload?.name || 'Value';
          const color = entry.color || entry.payload?.fill || '#10B981';
          return (
            <div key={idx} className="flex items-center justify-between gap-4">
              <span className="flex items-center gap-2 font-medium text-slate-800 dark:text-slate-100">
                <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ backgroundColor: color }} />
                {name}
              </span>
              <span className="font-mono font-bold tabular-nums text-slate-900 dark:text-white">
                {formatMoney(Number(entry.value || 0), currency)}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
};
