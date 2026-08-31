import { expect, it } from "vitest";
import { formatCurrency, formatDate, formatDateShort } from "./utils";

it("keeps a calendar date on its stated day, including DST boundaries", () => {
  expect(formatDate("2026-09-07")).toBe("Sep 7, 2026");
  expect(formatDateShort("2026-09-07")).toBe("Sep 7");
  expect(formatDate("2026-03-08")).toBe("Mar 8, 2026");
  expect(formatDate("2026-11-01")).toBe("Nov 1, 2026");
});

it("still interprets timestamps as instants in the viewer's timezone", () => {
  const instant = "2026-09-07T01:00:00Z";
  const expected = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", year: "numeric" }).format(new Date(instant));
  expect(formatDate(instant)).toBe(expected);
  expect(formatDate(new Date(instant))).toBe(expected);
});

it("preserves cents in invoice amounts and balances", () => {
  expect(formatCurrency("333.33")).toBe("$333.33");
  expect(formatCurrency("0.01")).toBe("$0.01");
});
