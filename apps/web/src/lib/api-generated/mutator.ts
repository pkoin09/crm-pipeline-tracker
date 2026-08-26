export const customFetch = async <T>(input: RequestInfo | URL, init?: RequestInit): Promise<T> => {
  const res = await fetch(input, init);
  if (!res.ok) {
    // Still parse error response to get error details
    const errorData = await res.json().catch(() => ({}));
    throw new Error(errorData.error?.message || res.statusText);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
};