const themedColor = (name) => ({ opacityValue }) => opacityValue !== undefined && Number.isFinite(Number(opacityValue))
  ? `color-mix(in srgb, var(${name}) ${Number(opacityValue) * 100}%, transparent)`
  : `var(${name})`;

/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{vue,ts}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        slate: {
          100: "var(--app-text)",
          400: "var(--app-muted)",
          600: "var(--app-border)",
          700: themedColor("--app-surface-raised"),
          800: "var(--app-surface)",
          900: "var(--app-bg)",
        },
        sky: { 500: "var(--app-accent-hover)", 600: "var(--app-accent)" },
      },
    },
  },
  plugins: [],
};
