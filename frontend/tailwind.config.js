/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        display: ['"Cormorant Garamond"', 'Georgia', 'serif'],
        sans: ['Manrope', 'system-ui', '-apple-system', 'Segoe UI', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'ui-monospace', 'Menlo', 'monospace'],
      },
      colors: {
        paper: '#F6F4EE',
        slip: '#FFFEFA',
        cream: '#FBF9F3',
        obsidian: '#050505',
        forest: '#1A5D47',
        pine: '#1A442F',
        mint: '#2DC68F',
        glow: '#2FD47A',
        ink: '#141414',
        soft: '#4A4741',
        muted: '#7A766E',
      },
    },
  },
  plugins: [],
};
