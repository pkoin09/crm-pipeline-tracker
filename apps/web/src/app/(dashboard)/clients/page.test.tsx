// @vitest-environment jsdom
import React from "react";
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import ClientsPage from "./page";
import { usersApi } from "@/lib/api";

vi.mock("@/lib/api", () => ({ usersApi: { list: vi.fn(), create: vi.fn(), update: vi.fn() } }));
afterEach(cleanup);

it("keeps the search input mounted and focused while the next result loads", async () => {
  vi.mocked(usersApi.list).mockResolvedValueOnce({ items: [], total: 0, total_pages: 1 });
  vi.mocked(usersApi.list).mockImplementationOnce(() => new Promise(() => {}));
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><ClientsPage /></QueryClientProvider>);
  await screen.findByText("No clients found");
  const input = screen.getByRole("textbox", { name: "Search clients" });
  input.focus();
  fireEvent.change(input, { target: { value: "Jane" } });
  await waitFor(() => expect(usersApi.list).toHaveBeenCalledWith(expect.objectContaining({ search: "Jane", page: 1 })));
  expect(screen.getByRole("textbox", { name: "Search clients" })).toBe(input);
  expect(document.activeElement).toBe(input);
});
