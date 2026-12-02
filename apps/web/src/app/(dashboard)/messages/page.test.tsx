// @vitest-environment jsdom
import React from "react";
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import MessagesPage from "./page";
import { jobsApi, meetingsApi } from "@/lib/api";

vi.mock("@/lib/api", () => ({
  allPages: async (fetchPage: (p: { page: number; page_size: number }) => Promise<{ items: unknown[] }>) =>
    (await fetchPage({ page: 1, page_size: 100 })).items,
  jobsApi: { list: vi.fn() },
  meetingsApi: { list: vi.fn(), create: vi.fn() },
}));
afterEach(() => { cleanup(); vi.clearAllMocks(); window.history.replaceState(null, "", "/"); });

const renderPage = () => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MessagesPage /></QueryClientProvider>
);

it("logs a message against the job picked by name", async () => {
  vi.mocked(jobsApi.list).mockResolvedValue({ items: [{ id: 7, client: "Jane Doe", title: "Portfolio site" }], total_pages: 1 });
  vi.mocked(meetingsApi.list).mockResolvedValue({ items: [], total_pages: 1 });
  vi.mocked(meetingsApi.create).mockResolvedValue({ id: 1 });
  renderPage();

  fireEvent.click(await screen.findByRole("button", { name: "Log message" }));
  const job = await screen.findByLabelText("Job *");
  await screen.findByRole("option", { name: /Jane Doe — Portfolio site/ });
  fireEvent.change(job, { target: { value: "7" } });
  fireEvent.change(screen.getByLabelText("Title *"), { target: { value: "Kickoff email follow-up" } });
  fireEvent.change(screen.getByLabelText("Date *"), { target: { value: "2024-09-01" } });
  fireEvent.change(screen.getByLabelText("Time *"), { target: { value: "16:45" } });
  fireEvent.change(screen.getByLabelText("Notes"), { target: { value: "Sent recap + next steps" } });
  fireEvent.click(screen.getAllByRole("button", { name: "Log message" }).at(-1)!);

  await waitFor(() => expect(meetingsApi.create).toHaveBeenCalledWith(7, {
    title: "Kickoff email follow-up", meeting_date: "2024-09-01", meeting_time: "16:45", notes: "Sent recap + next steps",
  }));
});

it("opens the form from the dashboard link and requires a job", async () => {
  window.history.replaceState(null, "", "/messages?new=1");
  vi.mocked(jobsApi.list).mockResolvedValue({ items: [], total_pages: 1 });
  vi.mocked(meetingsApi.list).mockResolvedValue({ items: [], total_pages: 1 });
  renderPage();

  fireEvent.change(await screen.findByLabelText("Title *"), { target: { value: "Call" } });
  fireEvent.click(screen.getAllByRole("button", { name: "Log message" }).at(-1)!);
  expect(await screen.findByText("Pick the job this message belongs to")).toBeTruthy();
  expect(meetingsApi.create).not.toHaveBeenCalled();
});
