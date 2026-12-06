import js from "@eslint/js";
import react from "eslint-plugin-react";
import reactHooks from "eslint-plugin-react-hooks";
import jsxA11y from "eslint-plugin-jsx-a11y";
import prettier from "eslint-config-prettier";
import tseslint from "typescript-eslint";
import qrI18n from "./eslint-rules/no-hardcoded-ui-string.js";

export default tseslint.config(
  { ignores: ["dist/**", "node_modules/**", "src/qr/vendor/**"] },
  {
    files: ["scripts/**/*.mjs", "eslint.config.js", "eslint-rules/**/*.js"],
    languageOptions: {
      globals: {
        console: "readonly",
        process: "readonly",
      },
    },
  },
  js.configs.recommended,
  ...tseslint.configs.recommended,
  {
    files: ["src/**/*.{ts,tsx}"],
    plugins: {
      react,
      "react-hooks": reactHooks,
      "jsx-a11y": jsxA11y,
      "qr-i18n": qrI18n,
    },
    languageOptions: {
      parserOptions: {
        ecmaFeatures: { jsx: true },
      },
    },
    settings: {
      react: { version: "detect" },
    },
    rules: {
      ...reactHooks.configs.recommended.rules,
      ...jsxA11y.flatConfigs.recommended.rules,
      "qr-i18n/no-hardcoded-ui-string": "error",
      "react/jsx-uses-vars": "error",
    },
  },
  prettier,
);
