import js from "@eslint/js";
import reactHooks from "eslint-plugin-react-hooks";
import reactRefresh from "eslint-plugin-react-refresh";
import globals from "globals";
import tseslint from "typescript-eslint";

export default tseslint.config(
  { ignores: ["dist", "coverage", "node_modules"] },
  {
    extends: [js.configs.recommended, ...tseslint.configs.strictTypeChecked],
    files: ["**/*.{ts,tsx}"],
    languageOptions: {
      ecmaVersion: 2022,
      globals: globals.browser,
      parserOptions: {
        project: ["./tsconfig.json"],
        tsconfigRootDir: import.meta.dirname,
      },
    },
    plugins: {
      "react-hooks": reactHooks,
      "react-refresh": reactRefresh,
    },
    rules: {
      ...reactHooks.configs.recommended.rules,
      "react-refresh/only-export-components": ["warn", { allowConstantExport: true }],
    },
  },

  // The charter's import direction: app -> pages -> features -> entities -> shared, and never
  // back up. Enforced here rather than left to review, after the same kind of rule on the
  // backend was found slipping once there were five slices to slip between. Each layer is
  // named separately because the rule is about what a layer may *not* reach, and stating it
  // once globally would also forbid the downward imports that are the whole point.
  {
    files: ["src/pages/**/*.{ts,tsx}"],
    rules: {
      "no-restricted-imports": [
        "error",
        {
          patterns: [
            {
              group: ["@app/*"],
              message: "A page may import features/, entities/ and shared/ only.",
            },
          ],
        },
      ],
    },
  },
  {
    files: ["src/features/**/*.{ts,tsx}"],
    rules: {
      "no-restricted-imports": [
        "error",
        {
          patterns: [
            {
              group: ["@app/*", "@pages/*", "@features/*"],
              message:
                "A feature may import entities/ and shared/ only. Cross-feature sharing means the code belongs in entities/ or shared/.",
            },
          ],
        },
      ],
    },
  },
  {
    files: ["src/entities/**/*.{ts,tsx}"],
    rules: {
      "no-restricted-imports": [
        "error",
        {
          patterns: [
            {
              group: ["@app/*", "@pages/*", "@features/*", "@entities/*"],
              message: "An entity may import shared/ only.",
            },
          ],
        },
      ],
    },
  },
  {
    files: ["src/shared/**/*.{ts,tsx}"],
    rules: {
      "no-restricted-imports": [
        "error",
        {
          patterns: [
            {
              group: ["@app/*", "@pages/*", "@features/*", "@entities/*"],
              message: "shared/ is the bottom layer and imports nothing above it.",
            },
          ],
        },
      ],
    },
  },
  {
    files: ["**/*.test.{ts,tsx}", "src/shared/test/**"],
    rules: {
      // A test asserting on an element it has just placed knows it is there; making that
      // explicit reads better than an optional chain that can never be taken.
      "@typescript-eslint/no-non-null-assertion": "off",
    },
  },
);
