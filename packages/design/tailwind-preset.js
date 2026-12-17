/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        canvas: "var(--canvas)",
        surface: "var(--surface)",
        "surface-raised": "var(--surface-raised)",
        ink: "var(--ink)",
        "ink-muted": "var(--ink-muted)",
        line: "var(--line)",
        primary: "var(--primary)",
        "primary-ink": "var(--primary-ink)",
        "primary-soft": "var(--primary-soft)",
        accent: "var(--accent)",
        success: "var(--success)",
        danger: "var(--danger)",
        "danger-ink": "var(--danger-ink)",
        info: "var(--info)",
      },
      fontFamily: {
        sans: [
          "Plus Jakarta Sans",
          "Anek Bangla",
          "Noto Sans Bengali",
          "system-ui",
          "sans-serif",
        ],
      },
      fontSize: {
        xs: ["12px", { lineHeight: "1.45" }],
        sm: ["13px", { lineHeight: "1.5" }],
        base: ["14px", { lineHeight: "1.5" }],
        md: ["16px", { lineHeight: "1.6" }],
        xl: ["20px", { lineHeight: "1.4" }],
        "2xl": ["24px", { lineHeight: "1.3" }],
        "3xl": ["30px", { lineHeight: "1.25" }],
        "4xl": ["40px", { lineHeight: "1.15" }],
        hero: ["56px", { lineHeight: "1.08" }],
      },
      fontWeight: {
        normal: "400",
        medium: "500",
        semibold: "600",
        bold: "700",
      },
      spacing: {
        1: "4px",
        2: "8px",
        3: "12px",
        4: "16px",
        6: "24px",
        8: "32px",
        12: "48px",
        16: "64px",
      },
      borderRadius: {
        control: "8px",
        card: "12px",
        overlay: "16px",
        widget: "20px",
        full: "9999px",
      },
      boxShadow: {
        elev1: "var(--shadow-1)",
        elev2: "var(--shadow-2)",
        elev3: "var(--shadow-3)",
      },
      transitionTimingFunction: {
        brand: "cubic-bezier(0.2, 0.8, 0.2, 1)",
      },
      transitionDuration: {
        fast: "150ms",
        base: "220ms",
      },
      keyframes: {
        "fade-in": {
          from: { opacity: "0" },
          to: { opacity: "1" },
        },
        "scale-in": {
          from: { opacity: "0", transform: "scale(0.98)" },
          to: { opacity: "1", transform: "scale(1)" },
        },
      },
      animation: {
        "fade-in": "fade-in 150ms cubic-bezier(0.2, 0.8, 0.2, 1)",
        "scale-in": "scale-in 220ms cubic-bezier(0.2, 0.8, 0.2, 1)",
      },
    },
  },
};
