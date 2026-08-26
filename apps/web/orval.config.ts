import { defineConfig } from "orval";

export default defineConfig({
  crm: {
    input: {
      target: "http://localhost:8000/openapi.json",
    },
    output: {
      mode: "tags-split",
      target: "src/lib/api-generated/index.ts",
      schemas: "src/lib/api-generated/schemas",
      client: "react-query",
      mock: true,
      override: {
        mutator: {
          path: "src/lib/api-generated/mutator.ts",
          name: "customFetch",
        },
      },
    },
  },
});