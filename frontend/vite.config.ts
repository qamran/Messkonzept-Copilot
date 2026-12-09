/// <reference types="vitest/config" />
import { execFileSync } from 'node:child_process'
import path from 'node:path'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

/**
 * MKC-616: the eval report files git tracks, so the eval reports page marks a file the dev
 * server reads but git does not track as "local, not committed". Null when git is missing (every
 * report then counts as committed; a production build only has committed files).
 */
function trackedEvalReports(): string[] | null {
  try {
    const out = execFileSync('git', ['ls-files', 'eval/reports'], {
      cwd: path.resolve(import.meta.dirname, '..'),
      encoding: 'utf8',
      stdio: ['ignore', 'pipe', 'ignore'],
    })
    return out.split(/\r?\n/).filter(Boolean)
  } catch {
    return null
  }
}

export default defineConfig({
  define: { __EVAL_TRACKED__: JSON.stringify(trackedEvalReports()) },
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: { '@': path.resolve(import.meta.dirname, './src') },
  },
  server: {
    host: 'localhost',
    port: 5173,
    strictPort: true,
    // MKC-616: the eval reports page reads `eval/reports/*.md` as raw text (`?raw`), which Vite
    // allows only inside these folders.
    fs: { allow: [import.meta.dirname, path.resolve(import.meta.dirname, '../eval/reports')] },
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    // Tests never read the real .env.local: they set what they need themselves.
    env: { VITE_API_URL: 'http://api.test', VITE_CLERK_PUBLISHABLE_KEY: '' },
    // MKC-595.12: the Review form tests type long text with userEvent; under a full parallel
    // run they passed alone but hit the 5 s default at random. 15 s keeps them stable.
    testTimeout: 15_000,
  },
})
