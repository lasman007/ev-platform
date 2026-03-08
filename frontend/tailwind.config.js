/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ['./src/**/*.{js,ts,jsx,tsx,mdx}'],
  theme: {
    extend: {
      colors: {
        brand: {
          50: '#edfcf2',
          100: '#d3f8e0',
          200: '#aaf0c5',
          300: '#73e3a3',
          400: '#3ace7d',
          500: '#16b364',
          600: '#0a9150',
          700: '#087442',
          800: '#095c37',
          900: '#084c2f',
        },
        surface: {
          0: '#030712',
          1: '#0a1120',
          2: '#0f172a',
          3: '#1e293b',
          4: '#334155',
        },
        volt: {
          DEFAULT: '#22d3ee',
          dim: '#0e7490',
        },
      },
      fontFamily: {
        display: ['"Instrument Sans"', 'system-ui', 'sans-serif'],
        body: ['"IBM Plex Sans"', 'system-ui', 'sans-serif'],
        mono: ['"IBM Plex Mono"', 'monospace'],
      },
      keyframes: {
        'fade-in': {
          '0%': { opacity: '0', transform: 'translateY(8px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        'pulse-dot': {
          '0%, 100%': { opacity: '1' },
          '50%': { opacity: '0.4' },
        },
      },
      animation: {
        'fade-in': 'fade-in 0.4s ease-out forwards',
        'pulse-dot': 'pulse-dot 2s ease-in-out infinite',
      },
    },
  },
  plugins: [],
};
