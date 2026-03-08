module.exports = {
  content: ["./src/**/*.{js,jsx,ts,tsx}"],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        board: {
          light: '#DEB887',
          dark: '#C4944A',
          grid: '#5C4033',
        },
        stone: {
          black: '#1a1a1a',
          white: '#f0f0f0',
        },
        bg: {
          primary: '#0f0f0f',
          secondary: '#1a1a2e',
          tertiary: '#16213e',
          card: '#1e1e30',
        },
        accent: {
          primary: '#e94560',
          secondary: '#0f3460',
          gold: '#d4a843',
          green: '#4ade80',
        }
      },
      fontFamily: {
        display: ['"Noto Serif"', 'serif'],
        mono: ['"JetBrains Mono"', 'monospace'],
      },
      animation: {
        'stone-place': 'stoneDrop 0.3s ease-out',
        'pulse-slow': 'pulse 3s cubic-bezier(0.4, 0, 0.6, 1) infinite',
        'fade-in': 'fadeIn 0.5s ease-out',
        'slide-up': 'slideUp 0.3s ease-out',
      },
      keyframes: {
        stoneDrop: {
          '0%': { transform: 'scale(0.5)', opacity: '0' },
          '70%': { transform: 'scale(1.1)' },
          '100%': { transform: 'scale(1)', opacity: '1' },
        },
        fadeIn: {
          '0%': { opacity: '0' },
          '100%': { opacity: '1' },
        },
        slideUp: {
          '0%': { transform: 'translateY(10px)', opacity: '0' },
          '100%': { transform: 'translateY(0)', opacity: '1' },
        },
      },
    },
  },
  plugins: [],
}
