/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "sans-serif"]
      },
      colors: {
        surface: "#1e293b",
        page: "#0f172a",
        primary: "#3b82f6",
        secondary: "#94a3b8"
      },
      boxShadow: {
        glow: "0 0 0 1px rgba(59,130,246,0.2), 0 12px 40px rgba(59,130,246,0.22)",
        glass: "0 10px 30px rgba(15,23,42,0.35)"
      },
      backgroundImage: {
        "hero-grid":
          "radial-gradient(circle at top left, rgba(59,130,246,0.18), transparent 32%), radial-gradient(circle at top right, rgba(139,92,246,0.16), transparent 28%), linear-gradient(180deg, rgba(15,23,42,0.95), rgba(15,23,42,1))"
      }
    }
  },
  plugins: []
}
