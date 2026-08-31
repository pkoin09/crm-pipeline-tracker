import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        border: "oklch(var(--border) / <alpha-value>)",
        input: "oklch(var(--input) / <alpha-value>)",
        ring: "oklch(var(--ring) / <alpha-value>)",
        background: "oklch(var(--background) / <alpha-value>)",
        foreground: "oklch(var(--foreground) / <alpha-value>)",
        primary: {
          DEFAULT: "oklch(var(--primary) / <alpha-value>)",
          foreground: "oklch(var(--primary-foreground) / <alpha-value>)",
          200: "oklch(var(--primary-200) / <alpha-value>)",
          300: "oklch(var(--primary-300) / <alpha-value>)",
          500: "oklch(var(--primary-700) / <alpha-value>)",
          600: "oklch(var(--primary-700) / <alpha-value>)",
          700: "oklch(var(--primary-700) / <alpha-value>)",
        },
        secondary: {
          DEFAULT: "oklch(var(--secondary) / <alpha-value>)",
          foreground: "oklch(var(--secondary-foreground) / <alpha-value>)",
        },
        destructive: {
          DEFAULT: "oklch(var(--destructive) / <alpha-value>)",
          foreground: "oklch(var(--destructive-foreground) / <alpha-value>)",
        },
        muted: {
          DEFAULT: "oklch(var(--muted) / <alpha-value>)",
          foreground: "oklch(var(--muted-foreground) / <alpha-value>)",
        },
        accent: {
          DEFAULT: "oklch(var(--accent) / <alpha-value>)",
          foreground: "oklch(var(--accent-foreground) / <alpha-value>)",
        },
        popover: {
          DEFAULT: "oklch(var(--popover) / <alpha-value>)",
          foreground: "oklch(var(--popover-foreground) / <alpha-value>)",
        },
        card: {
          DEFAULT: "oklch(var(--card) / <alpha-value>)",
          foreground: "oklch(var(--card-foreground) / <alpha-value>)",
        },
        brand: {
          50: "oklch(var(--brand-50) / <alpha-value>)",
          100: "oklch(var(--brand-100) / <alpha-value>)",
          200: "oklch(var(--brand-200) / <alpha-value>)",
          300: "oklch(var(--brand-300) / <alpha-value>)",
          400: "oklch(var(--brand-400) / <alpha-value>)",
          500: "oklch(var(--brand-500) / <alpha-value>)",
          600: "oklch(var(--brand-600) / <alpha-value>)",
          700: "oklch(var(--brand-700) / <alpha-value>)",
          800: "oklch(var(--brand-800) / <alpha-value>)",
          900: "oklch(var(--brand-900) / <alpha-value>)",
          ink: "oklch(var(--brand-ink) / <alpha-value>)",
        },
        base: {
          100: "oklch(var(--base-100) / <alpha-value>)",
          200: "oklch(var(--base-200) / <alpha-value>)",
          300: "oklch(var(--base-300) / <alpha-value>)",
          400: "oklch(var(--base-400) / <alpha-value>)",
          500: "oklch(var(--base-500) / <alpha-value>)",
          600: "oklch(var(--base-600) / <alpha-value>)",
          700: "oklch(var(--base-700) / <alpha-value>)",
          800: "oklch(var(--base-800) / <alpha-value>)",
          900: "oklch(var(--base-900) / <alpha-value>)",
        },
      },
      borderRadius: {
        lg: "var(--radius)",
        md: "calc(var(--radius) - 2px)",
        sm: "calc(var(--radius) - 4px)",
      },
      keyframes: {
        "accordion-down": {
          from: { height: "0" },
          to: { height: "var(--radix-accordion-content-height)" },
        },
        "accordion-up": {
          from: { height: "var(--radix-accordion-content-height)" },
          to: { height: "0" },
        },
      },
      animation: {
        "accordion-down": "accordion-down 0.2s ease-out",
        "accordion-up": "accordion-up 0.2s ease-out",
      },
    },
  },
  plugins: [],
};

export default config;
