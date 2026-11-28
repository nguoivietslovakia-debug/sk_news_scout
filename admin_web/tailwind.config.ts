import type { Config } from 'tailwindcss'

export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        ink: '#0f172a',
        brand: '#1d4ed8',
        panel: '#ffffff',
        canvas: '#f8fafc',
      },
    },
  },
  plugins: [],
} satisfies Config
