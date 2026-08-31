// @vitest-environment jsdom
import React from "react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import DashboardLayout from "./layout";

vi.mock("next/navigation", () => ({ usePathname: () => "/" }));
vi.mock("next-themes", () => ({ useTheme: () => ({ resolvedTheme: "light", setTheme: vi.fn() }) }));
vi.mock("sonner", () => ({ Toaster: () => null }));
vi.mock("next/link", () => ({
  default: ({ onClick, ...props }: React.AnchorHTMLAttributes<HTMLAnchorElement>) => (
    <a {...props} onClick={(event) => { event.preventDefault(); onClick?.(event); }} />
  ),
}));

let desktop: MediaQueryList;
beforeEach(() => {
  const events = new EventTarget();
  desktop = {
    matches: false,
    media: "(min-width: 1024px)",
    onchange: null,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener: events.addEventListener.bind(events),
    removeEventListener: events.removeEventListener.bind(events),
    dispatchEvent: events.dispatchEvent.bind(events),
  };
  vi.stubGlobal("matchMedia", vi.fn(() => desktop));
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("opens a modal menu, moves focus inside, and returns focus to the trigger after Escape", async () => {
  render(<DashboardLayout><h1>Dashboard content</h1></DashboardLayout>);
  const trigger = screen.getByRole("button", { name: "Open menu" });
  expect(screen.queryByRole("dialog")).toBeNull();
  trigger.focus();
  fireEvent.click(trigger);
  const menu = screen.getByRole("dialog", { name: "Main navigation" });
  expect(menu.contains(document.activeElement)).toBe(true);
  fireEvent.keyDown(document.activeElement!, { key: "Escape", code: "Escape" });
  await waitFor(() => {
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(document.activeElement).toBe(trigger);
  });
});

it("closes the menu when a navigation link is selected, including the current page", async () => {
  render(<DashboardLayout><h1>Dashboard content</h1></DashboardLayout>);
  const trigger = screen.getByRole("button", { name: "Open menu" });
  for (const destination of ["Jobs", "Dashboard"]) {
    fireEvent.click(trigger);
    const menu = screen.getByRole("dialog", { name: "Main navigation" });
    fireEvent.click(within(menu).getByRole("link", { name: destination }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  }
});

it("dismisses an open drawer when the viewport crosses the desktop breakpoint", async () => {
  render(<DashboardLayout><h1>Dashboard content</h1></DashboardLayout>);
  fireEvent.click(screen.getByRole("button", { name: "Open menu" }));
  expect(screen.getByRole("dialog", { name: "Main navigation" })).toBeTruthy();
  act(() => {
    Object.defineProperty(desktop, "matches", { value: true });
    desktop.dispatchEvent(new Event("change"));
  });
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
});
