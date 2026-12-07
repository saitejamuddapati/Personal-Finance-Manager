/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', 'Inter', 'system-ui', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
      colors: {
        obsidian: {
          950: '#070B12',
          900: '#0B111E',
          850: '#101829',
          800: '#162033',
        },
        sovereign: {
          400: '#34D399',
          500: '#10B981',
          600: '#059669',
        },
        champagne: {
          400: '#FBBF24',
          500: '#F59E0B',
        },
      },
      boxShadow: {
        wealth: '0 20px 50px -15px rgba(0, 0, 0, 0.55)',
        emeraldGlow: '0 0 30px -8px rgba(16, 185, 129, 0.35)',
      },
    },
  },
  plugins: [],
};
