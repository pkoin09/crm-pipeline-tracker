// Invoice types for the web app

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
  user?: {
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
  };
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

export interface PaymentResponse {
  job_id: number;
  seq: number;
  line?: number;
  amount: string;
  paid_date: string;
  already_paid: boolean;
}