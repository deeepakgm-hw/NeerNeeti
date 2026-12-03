/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        forest: '#123D2B',
        offwhite: '#F4F7F1',
        cardbg: '#F6F8F4',
        ink: '#0F1A14',
        turmeric: '#E8B33A',
        tealwater: '#0B6E79',
        clayred: '#B8402A',
        muted: '#4B5A52',
        line: '#DDE3DA',
        lowgreen: '#7F9A8C',
      },
      fontFamily: {
        display: ['"Bricolage Grotesque"', '"Noto Sans Kannada"', 'system-ui', 'sans-serif'],
        sans: ['Inter', '"Noto Sans Kannada"', 'system-ui', 'sans-serif'],
        kn: ['"Noto Sans Kannada"', 'system-ui', 'sans-serif'],
      },
      borderRadius: {
        card: '24px',
        pill: '999px',
      },
    },
  },
  plugins: [],
}
