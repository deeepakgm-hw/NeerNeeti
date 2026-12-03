/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        forest: '#16241F',
        offwhite: '#F7F5EF',
        cardbg: '#FAF9F5',
        ink: '#16241F',
        turmeric: '#D9714B',
        tealwater: '#1D8374',
        clayred: '#B25432',
        muted: '#737167',
        line: '#E6E3DB',
        lowgreen: '#637C6F',
      },
      fontFamily: {
        display: ['"Playfair Display"', 'Georgia', '"Noto Sans Kannada"', 'serif'],
        sans: ['Inter', '"Noto Sans Kannada"', 'system-ui', '-apple-system', 'sans-serif'],
        kn: ['"Noto Sans Kannada"', 'system-ui', 'sans-serif'],
      },
      borderRadius: {
        card: '14px',
        pill: '999px',
      },
    },
  },
  plugins: [],
}
