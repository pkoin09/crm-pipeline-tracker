import { ApiError } from "../api-error";

export const customFetch = async <T>(input: RequestInfo | URL, init?: RequestInit): Promise<T> => {
  const res = await fetch(input, init);
  if (!res.ok) {
    // Still parse error response to get error details
    const errorData = await res.json().catch(() => ({}));
    throw new ApiError(errorData.error?.message || res.statusText || `Request failed (${res.status})`, res.status, errorData.error?.details ?? errorData.detail);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
};