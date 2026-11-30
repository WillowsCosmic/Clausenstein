/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    './app/**/*.{js,ts,jsx,tsx}',
    './components/**/*.{js,ts,jsx,tsx}',
    './lib/**/*.{js,ts,jsx,tsx}',
  ],
  theme: {
    extend: {
      colors: {
        accent: {
          purple: '#8b5cf6',
          orange: '#f97316',
          red: '#ef4444',
          amber: '#f59e0b',
          gray: '#6b7280',
        },
      },
    },
  },
  plugins: [],
};