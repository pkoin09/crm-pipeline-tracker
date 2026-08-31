// @vitest-environment jsdom
import React from "react";
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { JobForm } from "./JobForm";

vi.mock("@/lib/api", () => ({
  allPages: async () => [
    { id: 1, name: "Same Name", email: "first@example.com" },
    { id: 2, name: "Same Name", email: "second@example.com" },
  ],
  usersApi: { list: vi.fn() },
}));

afterEach(cleanup);

it("submits the chosen client ID when clients share a name", async () => {
  const submit = vi.fn();
  render(<QueryClientProvider client={new QueryClient()}><JobForm onSubmit={submit} onClose={() => {}} /></QueryClientProvider>);
  await screen.findByRole("option", { name: "Same Name — second@example.com (#2)" });
  fireEvent.change(screen.getByLabelText("Client *"), { target: { value: "2" } });
  fireEvent.change(screen.getByLabelText("Job Title *"), { target: { value: "Second client job" } });
  fireEvent.click(screen.getByRole("button", { name: "Create Job" }));
  await waitFor(() => expect(submit).toHaveBeenCalledWith(expect.objectContaining({ user_id: 2, client: "Same Name", title: "Second client job" })));
});

it("sends explicit empty values when existing job fields are cleared", async () => {
  const submit = vi.fn();
  render(<QueryClientProvider client={new QueryClient()}><JobForm initialData={{ id: 8, user_id: 1, client: "Same Name", title: "Existing job", url: "https://example.com", pay: "1200" }} onSubmit={submit} onClose={() => {}} /></QueryClientProvider>);
  await screen.findByRole("option", { name: "Same Name — first@example.com (#1)" });
  for (const label of ["URL", "Pay"]) fireEvent.change(screen.getByLabelText(label), { target: { value: "" } });
  fireEvent.click(screen.getByRole("button", { name: "Update Job" }));
  await waitFor(() => expect(submit).toHaveBeenCalledWith(expect.objectContaining({ user_id: 1, url: "", pay: "" })));
});
