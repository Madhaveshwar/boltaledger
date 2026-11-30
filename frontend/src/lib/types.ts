export type Lang = "en" | "hi" | "te";
/** Reply style: pure Telugu/Hindi script, or romanized mixed Tanglish/Hinglish. */
export type ReplyLang = Lang | "hinglish" | "tanglish";
export type TxnType = "credit" | "payment" | "adjustment";

export interface Profile {
  email: string; is_demo_account: boolean; shop_name: string; owner_name: string; business_type: string;
  language: Lang; currency: "INR"; phone: string | null; onboarded: boolean;
  voice_replies: boolean; voice_rate: number; transcription: "browser" | "cloud";
}
export interface Session { token: string; expires_at: string; profile: Profile }
export interface Capabilities {
  ai_provider: string; ai_label: string; cloud_transcription: boolean; demo_mode: boolean;
  demo_login: { email: string; password: string } | null; languages: Lang[];
  tts?: { available: boolean; engine: string | null; engines: string[]; langs: string[] };
}
export type CustomerStatus = "settled" | "pending" | "partial" | "overdue" | "advance" | string;
export interface Customer {
  id: number; name: string; phone: string | null; notes: string | null; is_demo: boolean; created_at: string;
  total_credit_paise: number; total_payments_paise: number; total_adjustments_paise: number; balance_paise: number;
  txn_count: number; last_txn_at: string | null; last_payment_at: string | null; status: CustomerStatus;
  days_since_activity?: number;
}
export interface Txn {
  id: number; ref: string; customer_id: number; customer_name: string; type: TxnType; amount_paise: number;
  effect_paise: number; description: string; occurred_at: string; status: "active" | "reversed";
  reversed_at: string | null; reversal_reason: string | null; source: "manual" | "voice" | "demo"; is_demo: boolean;
}
export interface DayPoint { date: string; credit_paise: number; payments_paise: number; count: number }
export interface MonthPoint { month: string; credit_paise: number; payments_paise: number; count: number }
export interface Overview {
  as_of: string; total_customers: number; outstanding_paise: number; customers_owing: number; advance_paise: number;
  today: { credit_paise: number; collections_paise: number; count: number };
  month: { credit_paise: number; collections_paise: number; count: number };
  recent_transactions: Txn[]; pending_customers: Customer[]; daily_30: DayPoint[]; monthly_6: MonthPoint[];
  has_demo_data: boolean; has_own_data: boolean;
}
export interface PaymentsOverview {
  customers: Customer[]; outstanding_paise: number; customers_owing: number; advance_paise: number;
  status_counts: Record<string, number>; overdue_after_days: number;
}
export interface Report {
  from: string; to: string;
  totals: { credit_paise: number; payments_paise: number; adjustments_paise: number; count: number; net_change_paise: number };
  collection_rate_percent: number; outstanding_paise: number; customers_owing: number; advance_paise: number;
  daily: DayPoint[]; monthly: MonthPoint[]; top_outstanding: Customer[];
}
export interface Reply { text: string; speech: string; lang: string }
export interface Pending { id: string; summary: Record<string, any> }
export interface Interpretation {
  status: "confirm" | "needs_info" | "answer" | "unknown" | "cancelled" | "done";
  intent: string; provider: string; reply: Reply; pending: Pending | null; awaiting: string | null;
  context: Record<string, any> | null; choices: { label: string; reply: string }[]; data: any; notes: string[];
  transaction?: Txn; customer?: Customer; customers?: any[];
}
export interface ConfirmResult { status: "done"; reply: Reply; customer?: Customer; transaction?: Txn; customers?: any[]; replayed?: boolean; applied?: any }
export interface SandboxCustomer { id: number; name: string; balance_paise: number; status: string }
