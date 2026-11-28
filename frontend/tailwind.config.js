/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    './src/pages/**/*.{js,ts,jsx,tsx,mdx}',
    './src/components/**/*.{js,ts,jsx,tsx,mdx}',
    './src/app/**/*.{js,ts,jsx,tsx,mdx}',
  ],
  theme: {
    extend: {
      colors: {
        // Official Physics Wallah (PW) Color Palette
        pw: {
          royal: '#5A4BDA',     // Royal Blue (PRIMARY)
          deep: '#4437B8',      // Deep Blue
          violet: '#7363FC',    // Bright Violet
          lavender: '#D2CCFF',  // Soft Lavender
          grey: '#EAECEF',      // Light Grey
          white: '#FFFFFF',     // White
          yellow: '#FBDE47',    // Bright Yellow (brand accent)
          teal: '#024148',      // Deep Teal (brand accent)
          dark: '#0A0D1B',      // App Dark Canvas
          card: '#12162B',      // Card Surface
          cardBorder: '#23294C',// Card Border
        },
        brand: {
          50: '#F5F4FF',
          100: '#E8E5FE',
          200: '#D2CCFF',
          300: '#A99DFE',
          400: '#7363FC',
          500: '#5A4BDA',       // Primary Royal Blue
          600: '#4437B8',       // Deep Blue
          700: '#342996',
          800: '#261D74',
          900: '#1C155A',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'Roboto', 'sans-serif'],
        handwriting: ['"Patrick Hand"', 'cursive'],
      },
      animation: {
        'fade-in': 'fadeIn 0.3s ease-in-out',
        'slide-up': 'slideUp 0.3s ease-out',
        'pulse-soft': 'pulseSoft 2s infinite',
        'glow-pulse': 'glowPulse 2.5s infinite',
      },
      keyframes: {
        fadeIn: {
          '0%': { opacity: '0' },
          '100%': { opacity: '1' },
        },
        slideUp: {
          '0%': { transform: 'translateY(10px)', opacity: '0' },
          '100%': { transform: 'translateY(0)', opacity: '1' },
        },
        pulseSoft: {
          '0%, 100%': { opacity: '1' },
          '50%': { opacity: '0.6' },
        },
        glowPulse: {
          '0%, 100%': { boxShadow: '0 0 15px rgba(90, 75, 218, 0.4)' },
          '50%': { boxShadow: '0 0 30px rgba(115, 99, 252, 0.8)' },
        },
      },
    },
  },
  plugins: [],
};
