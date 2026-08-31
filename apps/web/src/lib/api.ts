import { customFetch as fetcher } from "./api-generated/mutator";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000/api/v1";

export { ApiError } from "./api-error";

async function request<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const url = `${API_BASE}${endpoint}`;

  return fetcher<T>(url, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
  });
}

export async function allPages<T>(fetchPage: (params: { page: number; page_size: number }) => Promise<{ items: T[]; total_pages: number }>): Promise<T[]> {
  const items: T[] = [];
  let page = 1;
  let totalPages = 1;
  do {
    const result = await fetchPage({ page, page_size: 100 });
    items.push(...result.items);
    totalPages = result.total_pages;
    page += 1;
  } while (page <= totalPages);
  return items;
}

export async function downloadDocument(url: string, filename: string): Promise<void> {
  const response = await fetch(url);
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.error?.message || body.detail || `Download failed (${response.status})`);
  }
  const blobUrl = URL.createObjectURL(await response.blob());
  const anchor = document.createElement("a");
  anchor.href = blobUrl;
  anchor.download = filename;
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
}

export const jobsApi = {
  list: (params?: {
    page?: number;
    page_size?: number;
    status?: string;
    search?: string;
    sort_by?: string;
    sort_desc?: boolean;
  }) => {
    const searchParams = new URLSearchParams();
    if (params) {
      Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined && value !== null) {
          searchParams.append(key, String(value));
        }
      });
    }
    return request<any>(`/jobs?${searchParams.toString()}`);
  },

  get: (id: number) => request<any>(`/jobs/${id}`),

  create: (data: any) => request<any>("/jobs", {
    method: "POST",
    body: JSON.stringify(data),
  }),

  update: (id: number, data: any) => request<any>(`/jobs/${id}`, {
    method: "PATCH",
    body: JSON.stringify(data),
  }),

  transition: (id: number, status: string) => request<any>(`/jobs/${id}/status`, {
    method: "POST",
    body: JSON.stringify({ status }),
  }),

  delete: (id: number) => request<void>(`/jobs/${id}`, { method: "DELETE" }),

  pipeline: () => request<any>("/jobs/pipeline"),
};

export const invoicesApi = {
  list: (params?: {
    search?: string;
    page?: number;
    page_size?: number;
    status?: string;
  }) => {
    const searchParams = new URLSearchParams();
    if (params) {
      Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined && value !== null) {
          searchParams.append(key, String(value));
        }
      });
    }
    return request<any>(`/invoices?${searchParams.toString()}`);
  },

  create: (jobId: number, data: any) => request<any>(`/jobs/${jobId}/invoices`, {
    method: "POST",
    body: JSON.stringify(data),
  }),

  get: (jobId: number, seq: number) => request<any>(`/jobs/${jobId}/invoices/${seq}`),

  pay: (jobId: number, seq: number, data: any) => request<any>(`/jobs/${jobId}/invoices/${seq}/pay`, {
    method: "POST",
    body: JSON.stringify(data),
  }),

  pdf: (jobId: number, seq: number) => `${API_BASE}/jobs/${jobId}/invoices/${seq}/pdf`,
  preview: (jobId: number, seq: number) => `${API_BASE}/jobs/${jobId}/invoices/${seq}/preview`,
};

export const usersApi = {
  list: (params?: {
    page?: number;
    page_size?: number;
    search?: string;
  }) => {
    const searchParams = new URLSearchParams();
    if (params) {
      Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined && value !== null) {
          searchParams.append(key, String(value));
        }
      });
    }
    return request<any>(`/users?${searchParams.toString()}`);
  },

  search: (q: string, limit = 10) =>
    request<any>(`/users/search?q=${encodeURIComponent(q)}&limit=${limit}`),

  create: (data: any) => request<any>("/users", {
    method: "POST",
    body: JSON.stringify(data),
  }),

  get: (id: number) => request<any>(`/users/${id}`),

  update: (id: number, data: any) => request<any>(`/users/${id}`, {
    method: "PATCH",
    body: JSON.stringify(data),
  }),
};

export const meetingsApi = {
  list: (params?: {
    page?: number;
    page_size?: number;
    job_id?: number;
  }) => {
    const searchParams = new URLSearchParams();
    if (params) {
      Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined && value !== null) {
          searchParams.append(key, String(value));
        }
      });
    }
    return request<any>(`/meetings?${searchParams.toString()}`);
  },

  create: (jobId: number, data: any) => request<any>(`/jobs/${jobId}/meetings`, {
    method: "POST",
    body: JSON.stringify(data),
  }),

  get: (jobId: number, meetingId: number) => request<any>(`/jobs/${jobId}/meetings/${meetingId}`),

  update: (jobId: number, meetingId: number, data: any) => request<any>(`/jobs/${jobId}/meetings/${meetingId}`, {
    method: "PATCH",
    body: JSON.stringify(data),
  }),

  delete: (jobId: number, meetingId: number) => request<void>(`/jobs/${jobId}/meetings/${meetingId}`, { method: "DELETE" }),
};

export const documentsApi = {
  proposal: {
    generate: (jobId: number, notes?: string) => request<any>(`/documents/jobs/${jobId}/proposal`, {
      method: "POST",
      body: JSON.stringify({ extra_notes: notes }),
    }),
    download: (jobId: number) => `${API_BASE}/documents/jobs/${jobId}/proposal/download`,
  },
  contract: {
    generate: (jobId: number) => request<any>(`/documents/jobs/${jobId}/contract`, {
      method: "POST",
    }),
    download: (jobId: number) => `${API_BASE}/documents/jobs/${jobId}/contract/download`,
  },
};

export const dashboardApi = {
  get: () => request<any>("/dashboard"),
  revenue: (months: number) => request<any>(`/dashboard/revenue?months=${months}`),
};