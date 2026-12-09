export interface Paginated<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export type MemberStatus = "active" | "inactive";

export interface Member {
  id: number;
  name: string;
  member_id?: string;
  phone: string;
  address?: string;
  notes?: string;
  target_amount?: string | null;
  remaining_balance?: string | null;
  overpaid_amount?: string | null;
  txn_count?: number;
  status: MemberStatus;
  joined_on?: string;
  created_at?: string;
  total_paid?: number | string;
}

export type PaymentMethod = "cash" | "upi";

export interface Payment {
  id: number;
  member: number;
  member_name?: string;
  amount: number | string;
  date: string;
  method: PaymentMethod;
  reference?: string;
  description?: string;
  receipt_no?: string;
  created_at?: string;
  status?: "confirmed" | "reversed";
  member_code?: string;
  time?: string;
  recorded_by?: string;
  reversal_reason?: string | null;
}

export interface Donation {
  id: number;
  donor_name: string;
  donor_phone?: string;
  amount: number | string;
  date: string;
  purpose?: string;
  created_at?: string;
}

export interface AuditLog {
  id: number;
  timestamp: string;
  actor?: string;
  action: string;
  entity_type?: string;
  entity_id?: string | number | null;
  description?: string;
}

/* Expense Types */

export interface ExpenseCategory {
  id: number;
  name: string;
  description?: string;
  created_at?: string;
}

export interface Expense {
  id: number;
  title: string;
  amount: number | string;
  category: number;
  category_name?: string;
  date: string;
  description?: string;
  payment_method?: PaymentMethod;
  reference?: string;
  created_at?: string;
}

export interface Split {
  total: number | string;
  paid: number | string;
  remaining: number | string;
}

export interface ExpenseSummary {
  total_expenses: number | string;
  expense_count?: number;
  category_breakdown?: {
    category: string;
    amount: number | string;
  }[];
}

export interface AuthUser {
  username: string;
  email?: string;
  first_name?: string;
  last_name?: string;
  is_staff?: boolean;
  is_superuser?: boolean;
  role?: string;
  last_login?: string | null;
  groups?: string[];
  role_code?: string;
  permissions?: string[];
  mfa_enabled?: boolean;
}

export interface MonthlyPoint {
  month: string;
  payments: number | string;
  donations: number | string;
  expenses?: number | string;
}

export interface Summary {
  total_members: number;
  total_payments: number | string;
  total_donations: number | string;
  total_expenses?: number | string;
  net_balance?: number | string;
  available_balance?: Split;
  monthly?: MonthlyPoint[];
}

export interface MemberReportRow {
  member_id: number;
  member_name: string;
  phone?: string;
  payment_count?: number;
  total_paid: number | string;
}
