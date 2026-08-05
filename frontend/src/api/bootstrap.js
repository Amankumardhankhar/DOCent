// The server embeds this session's documents and history in the HTML, so the
// first paint needs no API round trips. Absent during local dev, where Vite
// serves index.html directly — callers fall back to fetching.
const data = typeof window !== 'undefined' ? window.__DOCENT_BOOTSTRAP__ : null

// Each slice is handed out once. After the first render the client owns that
// state, so a remount should re-fetch rather than resurrect a stale snapshot.
const taken = new Set()

export function takeBootstrap(key) {
  if (!data || taken.has(key)) return null
  taken.add(key)
  return data[key] ?? null
}
