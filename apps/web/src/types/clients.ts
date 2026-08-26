// Client types for the web app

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