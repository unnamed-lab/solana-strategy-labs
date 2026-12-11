import next from "eslint-config-next";

const config = [
  ...next,
  {
    ignores: [".next/**", ".next-e2e/**", "next-env.d.ts", "coverage/**", "node_modules/**"],
  },
  {
    files: ["**/*.ts", "**/*.tsx"],
    rules: {
      // The contract is parsed at every boundary, so `any` would defeat it.
      "@typescript-eslint/no-explicit-any": "error",
      "no-console": ["error", { allow: ["warn", "error"] }],
    },
  },
];

export default config;
