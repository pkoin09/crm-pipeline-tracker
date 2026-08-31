// Shared types between API and Web

// Job types
export type JobStatus =
  | "APPLIED"
  | "PROPOSED"
  | "ACCEPTED"
  | "ACTIVE"
  | "COMPLETED"
  | "INVOICED"
  | "PAID"
  | "DENIED";

export const ALLOWED_TRANSITIONS: Record<JobStatus, JobStatus[]> = {
  APPLIED: ["PROPOSED", "DENIED"],
  PROPOSED: ["ACCEPTED", "DENIED"],
  ACCEPTED: ["COMPLETED", "INVOICED", "DENIED"],
  ACTIVE: ["COMPLETED", "DENIED", "PAID"],
  COMPLETED: ["INVOICED", "PAID", "DENIED"],
  INVOICED: ["PAID", "DENIED"],
  PAID: [],
  DENIED: [],
};

export interface Job {
  id: number;
  client: string;
  title: string;
  url: string;
  pay: string;
  city?: string;
  status: JobStatus;
  applied_date: string;
  follow_up_date?: string;
  proposed_date?: string;
  contract_date?: string;
  invoice_date?: string;
  paid_date?: string;
  user_id?: number;
  folder_path: string;
}

export interface JobCreate {
  client: string;
  title: string;
  url?: string;
  pay?: string;
  city?: string;
}

export interface JobUpdate {
  title?: string;
  url?: string;
  pay?: string;
  status?: JobStatus;
}

export interface PipelineCounts {
  APPLIED: number;
  PROPOSED: number;
  ACCEPTED: number;
  ACTIVE: number;
  COMPLETED: number;
  INVOICED: number;
  PAID: number;
  DENIED: number;
}

// Invoice types
export type InvoiceStatus = "SENT" | "PAID" | "PARTIAL" | "OVERDUE";

export interface InvoiceScheduleLine {
  line: number;
  due_date: string;
  amount: string;
}

export interface InvoicePayment {
  id: number;
  line?: number;
  amount: string;
  paid_date: string;
  notes?: string;
}

export interface Invoice {
  invoice_number: string;
  job_id: number;
  seq: number;
  client: string;
  title: string;
  doc_date: string;
  memo?: string;
  folder_path: string;
  schedule: InvoiceScheduleLine[];
  payments: InvoicePayment[];
  status: InvoiceStatus;
  total: string;
  balance: string;
  user?: ClientProfile;
}

export interface InvoiceCreate {
  amount: string;
  installments?: number;
  every?: "month" | "week" | "days";
  first_due?: string;
  anchor_day?: number;
  memo?: string;
}

export interface PaymentCreate {
  line?: number;
  amount?: string;
  paid_date?: string;
  notes?: string;
}

// User/Client types
export interface ClientProfile {
  id: number;
  name: string;
  city?: string;
  state?: string;
  country: string;
  address?: string;
  postal_code?: string;
  email?: string;
  phone?: string;
  contact?: string;
  created_at: string;
}

export interface UserSearchResult {
  id: number;
  name: string;
  city?: string;
  email?: string;
}

// Meeting types
export interface Meeting {
  id: number;
  job_id: number;
  meeting_date: string;
  meeting_time: string;
  title: string;
  notes?: string;
  description?: string;
}

export interface MeetingCreate {
  meeting_date: string;
  meeting_time: string;
  title: string;
  notes?: string;
  description?: string;
}

// Event types
export interface Event {
  id: number;
  kind: string;
  doc_path?: string;
  occurred_at: string;
  notes?: string;
}

// Dashboard types
export interface DashboardStats {
  active_jobs: number;
  proposed_jobs: number;
  completed_jobs: number;
  paid_jobs: number;
  overdue_invoices: number;
  revenue_mtd: string;
  revenue_ytd: string;
}

export interface RevenuePoint {
  month: string;
  revenue: string;
  invoice_count: number;
}

export interface OverdueInvoice {
  job_id: number;
  seq: number;
  client: string;
  title: string;
  total: string;
  balance: string;
  due_date: string;
  days_overdue: number;
  aging_bucket: string;
}

export interface FollowUpJob {
  job_id: number;
  client: string;
  title: string;
  status: JobStatus;
  follow_up_date: string;
  days_until_due: number;
}

export interface ActivityEvent {
  id: number;
  job_id: number;
  job_title: string;
  client: string;
  kind: string;
  doc_path?: string;
  occurred_at: string;
  notes?: string;
}

export interface DashboardResponse {
  stats: DashboardStats;
  pipeline: PipelineCounts;
  revenue: RevenuePoint[];
  overdue: OverdueInvoice[];
  followups: FollowUpJob[];
  activity: ActivityEvent[];
}

// API Response wrappers
export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface ApiError {
  error: {
    code: number;
    message: string;
    details?: any;
    request_id?: string;
  };
}