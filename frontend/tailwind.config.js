/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx,ts,tsx}"],
  theme: {
    extend: {
      colors: {
        tg: {
          bg: "var(--tg-bg)",
          secondary: "var(--tg-secondary-bg)",
          text: "var(--tg-text)",
          hint: "var(--tg-hint)",
          button: "var(--tg-button)",
          buttonText: "var(--tg-button-text)",
          border: "var(--tg-border)",
          card: "var(--tg-card)",
          success: "var(--tg-success)",
          danger: "var(--tg-danger)",
          link: "var(--tg-link)",
          accent: "var(--tg-accent)",
        },
      },
      borderRadius: {
        card: "18px",
      },
      boxShadow: {
        card: "0 8px 24px rgba(0, 0, 0, 0.06)",
      },
    },
  },
  plugins: [],
};
