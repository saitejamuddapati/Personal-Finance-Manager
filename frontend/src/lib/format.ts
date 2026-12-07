const CURRENCY_LOCALES: Record<string, string> = {
  INR: 'en-IN',
  USD: 'en-US',
  EUR: 'de-DE',
  GBP: 'en-GB',
  JPY: 'ja-JP',
};

export function formatMoney(amount: number | undefined | null, currency = 'INR'): string {
  const val = Number(amount || 0);
  const code = (currency || 'INR').toUpperCase();
  const locale = CURRENCY_LOCALES[code] || 'en-IN';
  try {
    return new Intl.NumberFormat(locale, {
      style: 'currency',
      currency: code,
      maximumFractionDigits: 2,
    }).format(val);
  } catch {
    return `₹${val.toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
  }
}

export function formatCompactMoney(amount: number | undefined | null, currency = 'INR'): string {
  const val = Number(amount || 0);
  const code = (currency || 'INR').toUpperCase();
  const locale = CURRENCY_LOCALES[code] || 'en-IN';
  try {
    return new Intl.NumberFormat(locale, {
      style: 'currency',
      currency: code,
      notation: 'compact',
      maximumFractionDigits: 1,
    }).format(val);
  } catch {
    return `₹${val.toFixed(0)}`;
  }
}
