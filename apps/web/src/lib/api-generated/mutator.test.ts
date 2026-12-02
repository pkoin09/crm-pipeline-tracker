import { afterEach, expect, it, vi } from "vitest";
import { customFetch } from "./mutator";
import { ApiError } from "../api-error";

afterEach(() => vi.unstubAllGlobals());

it("preserves the API status and validation details", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({
    error: { message: "Validation error", details: { field: "name" } },
  }), { status: 422 })));
  await expect(customFetch("/users")).rejects.toMatchObject({
    name: "ApiError", status: 422, message: "Validation error", details: { field: "name" },
  });
});

it("reports a non-JSON server failure", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("Internal Server Error", {
    status: 500, statusText: "Internal Server Error",
  })));
  await expect(customFetch("/users")).rejects.toBeInstanceOf(ApiError);
});
