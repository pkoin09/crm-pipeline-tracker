export type JobStatus =
  | "APPLIED"
  | "PROPOSED"
  | "ACCEPTED"
  | "ACTIVE"
  | "COMPLETED"
  | "INVOICED"
  | "PAID"
  | "DENIED";

export const ALLOWED_TRANSITIONS: Record<JobStatus, Set<JobStatus>> = {
  APPLIED: new Set(["PROPOSED", "DENIED"]),
  PROPOSED: new Set(["ACCEPTED", "DENIED"]),
  ACCEPTED: new Set(["ACTIVE", "COMPLETED", "INVOICED", "DENIED"]),
  ACTIVE: new Set(["COMPLETED", "DENIED", "PAID"]),
  COMPLETED: new Set(["INVOICED", "PAID", "DENIED"]),
  INVOICED: new Set(["PAID", "DENIED"]),
  PAID: new Set(),
  DENIED: new Set(),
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