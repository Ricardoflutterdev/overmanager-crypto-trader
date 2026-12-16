import { defineConfig } from 'astro/config';
import node from '@astrojs/node';

// SSR: el HTML se arma en el servidor con los datos vivos del bot, y el
// frontend nunca ve la IP del servidor ni ninguna credencial.
export default defineConfig({
  output: 'server',
  adapter: node({ mode: 'standalone' }),
  server: { host: '0.0.0.0', port: Number(process.env.PORT) || 8899 },
  build: { format: 'file', inlineStylesheets: 'always' },
  compressHTML: true,
  security: {
    checkOrigin: true,
  },
});
