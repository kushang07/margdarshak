/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      backgroundColor: {
        'white/8': 'rgba(255,255,255,0.08)',
      },
    },
  },
  plugins: [],
}
