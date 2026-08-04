/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // Retro-futuristic palette: warm tungsten, aged brass, CRT phosphor
        'retro': {
          'cream':   '#f5e6d3',
          'brass':   '#d4a574',
          'copper':  '#c17f4e',
          'walnut':  '#5c3d2e',
          'slate':   '#2d3436',
          'midnight':'#0d1117',
          'crt':     '#33ff33',
          'amber':   '#ffb000',
          'tube':    '#ff6b35',
        }
      },
      fontFamily: {
        'mono': ['"Space Mono"', 'Courier New', 'monospace'],
        'display': ['"Playfair Display"', 'Georgia', 'serif'],
        'body': ['"IBM Plex Sans"', 'system-ui', 'sans-serif'],
      },
      animation: {
        'crt-flicker': 'flicker 0.15s infinite',
        'warm-glow': 'glow 2s ease-in-out infinite alternate',
      },
      keyframes: {
        flicker: {
          '0%, 100%': { opacity: '1' },
          '50%': { opacity: '0.98' },
        },
        glow: {
          '0%': { filter: 'brightness(1)' },
          '100%': { filter: 'brightness(1.05)' },
        }
      }
    },
  },
  plugins: [],
}
