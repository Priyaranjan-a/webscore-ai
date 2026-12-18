/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'sans-serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
      colors: {
        navy: {
          950: '#060A16',
          900: '#0B1121',
          850: '#0E162B',
          800: '#131D38',
          700: '#1B284C',
        },
      },
      boxShadow: {
        glow: '0 0 0 1px rgba(99, 102, 241, 0.25), 0 12px 40px -12px rgba(79, 70, 229, 0.35)',
        card: '0 10px 30px -15px rgba(2, 6, 23, 0.45)',
      },
    },
  },
  plugins: [],
};
