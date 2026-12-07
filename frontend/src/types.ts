export interface User {
  user_id: string;
  username: string;
  email?: string | null;
  full_name?: string | null;
  role: string;
  preferred_currency: string;
  last_login?: string | null;
  created_at?: string | null;
}

export interface Transaction {
  transaction_hash: string;
  upload_id: string;
  date: string;
  description: string;
  amount: number;
  currency: string;
  transaction_type: 'debit' | 'credit' | 'transfer';
  category: string | null;
  merchant: string | null;
  source_type: string;
  payment_rail: string;
  upi_vpa?: string | null;
  notes?: string | null;
  duplicate_flag: boolean;
}

export interface BudgetStatus {
  budget_id: string;
  category: string;
  budget_amount: number;
  currency: string;
  period: string;
  alert_threshold: number;
  spent_amount: number;
  remaining_amount: number;
  utilization_pct: number;
  status: 'ok' | 'warning' | 'exceeded';
  notes?: string | null;
}

export interface SubscriptionItem {
  sub_id: string;
  merchant: string;
  amount: number;
  currency: string;
  frequency: string;
  last_charged: string;
  next_expected?: string | null;
  confidence: number;
  status: 'active' | 'paused' | 'cancelled';
  category: string;
  auto_detected: boolean;
}

export interface SavingsGoal {
  goal_id: string;
  name: string;
  category: string;
  target_amount: number;
  current_amount: number;
  monthly_contribution: number;
  currency: string;
  target_date?: string | null;
  priority: 'high' | 'medium' | 'low';
  status: string;
  progress_pct: number;
  remaining_amount: number;
  projected_months?: number | null;
  projected_completion_date?: string | null;
}

export interface LinkedAccount {
  account_id: string;
  account_name: string;
  account_type: 'bank' | 'upi' | 'credit_card' | 'wallet' | 'investment' | 'loan' | 'cash';
  institution?: string | null;
  masked_number?: string | null;
  upi_vpa?: string | null;
  currency: string;
  balance: number;
  is_active: boolean;
  last_synced_at?: string | null;
}

export interface Insight {
  type: string;
  priority: 'high' | 'medium' | 'low';
  title: string;
  description: string;
  action: string;
  potential_savings: number;
}

export interface AnomalyItem {
  type: string;
  severity: 'high' | 'medium' | 'low';
  message: string;
  z_score?: number;
  category?: string;
  merchant?: string;
  transaction?: {
    hash?: string;
    date?: string;
    description?: string;
    merchant?: string;
    category?: string;
    amount?: number;
    currency?: string;
  };
}

export interface ChatMsg {
  message_id?: string;
  role: 'user' | 'assistant';
  content: string;
  intent?: string;
  timestamp?: string;
}

export type NavTab =
  | 'dashboard'
  | 'transactions'
  | 'analytics'
  | 'budgets'
  | 'subscriptions'
  | 'anomalies'
  | 'wealth'
  | 'assistant'
  | 'reports';
