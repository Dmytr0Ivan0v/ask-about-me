import { defineConfig, envField } from 'astro/config';
import svelte from '@astrojs/svelte';

const TURNSTILE = 'https://challenges.cloudflare.com';

export default defineConfig({
  // absolute URLs for canonical, hreflang alternates and Open Graph
  site: 'https://ask.devspace.pp.ua',
  integrations: [svelte()],
  // a CSP meta tag on every page with hashes of the scripts and styles Astro emits;
  // nginx adds the directives a meta tag cannot carry (frame-ancestors).
  // Turnstile loads its script and runs the check in an iframe from its own origin.
  security: {
    csp: {
      scriptDirective: { resources: ["'self'", TURNSTILE] },
      directives: [
        "default-src 'self'",
        "img-src 'self' data:",
        "connect-src 'self'",
        `frame-src ${TURNSTILE}`,
        "object-src 'none'",
        "base-uri 'self'",
      ],
    },
  },
  markdown: { syntaxHighlight: false },
  i18n: {
    locales: ['en', 'uk'],
    defaultLocale: 'en',
  },
  env: {
    schema: {
      // public by design: the widget key is in every page; the build fails without it
      TURNSTILE_SITE_KEY: envField.string({ context: 'client', access: 'public' }),
    },
  },
  vite: {
    // the secrets file of the API holds the site key too; only the schema variables reach the pages
    envDir: '../deploy',
    // make api serves FastAPI on 8041; in production nginx routes /api the same way
    server: { proxy: { '/api': 'http://127.0.0.1:8041', '/admin/api': 'http://127.0.0.1:8041' } },
  },
});
