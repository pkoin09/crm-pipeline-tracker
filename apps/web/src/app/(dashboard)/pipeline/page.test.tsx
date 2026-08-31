// @vitest-environment jsdom
import React from "react";
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import PipelinePage from "./page";
vi.mock("@/lib/api", () => ({ jobsApi: { list: vi.fn(), transition: vi.fn() }, allPages: vi.fn() }));
afterEach(cleanup);

it("renders jobs from the array cache shared with invoice creation", () => {
  const client = new QueryClient({ defaultOptions: { queries: { staleTime: Infinity } } });
  client.setQueryData(["jobs", "all"], [{ id: 2, client: "Jane Doe", title: "Portfolio", status: "APPLIED", pay: "0", folder_path: "" }]);
  render(<QueryClientProvider client={client}><PipelinePage /></QueryClientProvider>);
  expect(screen.getByText("Portfolio")).toBeTruthy();
  expect(screen.getByText("Jane Doe")).toBeTruthy();
});
