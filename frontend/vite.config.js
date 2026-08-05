import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { readFileSync, rmSync } from 'node:fs'
import { resolve } from 'node:path'

// Every request to the Space costs 1.5-3s of proxy latency regardless of
// payload, and the browser cannot start fetching the bundle until it has
// parsed index.html. Folding the bundle into the HTML removes that second
// round trip entirely — worth far more here than the caching it gives up.
function inlineBundle() {
  return {
    name: 'inline-bundle',
    apply: 'build',
    enforce: 'post',
    generateBundle(_options, bundle) {
      const html = Object.values(bundle).find(f => f.fileName === 'index.html')
      if (!html) return

      const inlined = []
      for (const file of Object.values(bundle)) {
        if (file.fileName === 'index.html') continue

        if (file.fileName.endsWith('.js') && file.type === 'chunk') {
          const tag = new RegExp(
            `<script[^>]*src="[^"]*${file.fileName.split('/').pop()}"[^>]*></script>`
          )
          if (tag.test(html.source)) {
            // Replacer function, not a string: minified code contains `$&`
            // and friends, which String.replace would expand as substitution
            // patterns and splice the original tag back in.
            html.source = html.source.replace(
              tag,
              () => `<script type="module">${file.code}</script>`
            )
            inlined.push(file.fileName)
          }
        }

        if (file.fileName.endsWith('.css') && file.type === 'asset') {
          const tag = new RegExp(
            `<link[^>]*href="[^"]*${file.fileName.split('/').pop()}"[^>]*>`
          )
          if (tag.test(html.source)) {
            html.source = html.source.replace(tag, () => `<style>${file.source}</style>`)
            inlined.push(file.fileName)
          }
        }
      }

      // Drop the now-unreferenced assets so they aren't shipped twice.
      for (const name of inlined) delete bundle[name]
    },
  }
}

export default defineConfig({
  plugins: [react(), inlineBundle()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
})
