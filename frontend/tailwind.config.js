/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        mono: ['ui-monospace', 'SFMono-Regular', 'Menlo', 'Consolas', 'monospace'],
      },
      colors: {
        canvas: '#F6F7FB',
        surface: '#FFFFFF',
        line: '#E2E8F0',
        ink: '#0F172A',
        muted: '#475569',
        subtle: '#64748B',
        brand: {
          50: '#EEF2FF',
          600: '#4F46E5',
          700: '#4338CA',
        },
        ok: {
          50: '#ECFDF5',
          700: '#047857',
        },
        warn: {
          50: '#FFFBEB',
          700: '#B45309',
        },
        danger: {
          50: '#FFF1F2',
          100: '#FFE4E6',
          200: '#FECDD3',
          700: '#BE123C',
        },
        info: {
          50: '#E0F2FE',
          700: '#0369A1',
        },
      },
    },
  },
  plugins: [],
}
