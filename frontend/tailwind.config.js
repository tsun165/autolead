/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        primary: '#006AF5',
        // Neutrals swap in dark mode (index.css); everything else stays the same.
        background: 'rgb(var(--c-background) / <alpha-value>)',
        surface: 'rgb(var(--c-surface) / <alpha-value>)',
        border: 'rgb(var(--c-border) / <alpha-value>)',
        muted: 'rgb(var(--c-muted) / <alpha-value>)',
        textMain: 'rgb(var(--c-text) / <alpha-value>)',
        pastel: {
          red: '#FDEBEC',
          redText: '#9F2F2D',
          blue: '#E1F3FE',
          blueText: '#1F6C9F',
          green: '#EDF3EC',
          greenText: '#346538',
          yellow: '#FBF3DB',
          yellowText: '#956400',
        }
      },
      fontFamily: {
        sans: ['"Be Vietnam Pro"', 'sans-serif'],
        mono: ['"Geist Mono"', '"SF Mono"', '"JetBrains Mono"', 'monospace'],
      },
    },
  },
  plugins: [
    require('@tailwindcss/typography'),
  ],
}
