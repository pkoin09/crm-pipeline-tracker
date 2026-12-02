import { describe, expect, it, vi } from "vitest";
import { allPages } from "./api";

describe("paginated selectors", () => {
  it("includes records beyond the first 100 without exceeding the API limit", async () => {
    const fetchPage = vi.fn(async ({ page, page_size }: { page: number; page_size: number }) => {
      expect(page_size).toBeLessThanOrEqual(100);
      const count = page === 1 ? 100 : 2;
      return { items: Array.from({ length: count }, (_, index) => ({ id: (page - 1) * 100 + index + 1 })), total_pages: 2 };
    });
    const records = await allPages(fetchPage);
    expect(records).toHaveLength(102);
    expect(records[101].id).toBe(102);
    expect(fetchPage).toHaveBeenCalledTimes(2);
  });

  it("surfaces a failed later page instead of presenting a partial client list", async () => {
    const fetchPage = vi.fn().mockResolvedValueOnce({ items: [{ id: 1 }], total_pages: 2 }).mockRejectedValueOnce(new Error("Unavailable"));
    await expect(allPages(fetchPage)).rejects.toThrow("Unavailable");
  });
});
