import { request } from 'node:http'
import { pipeline } from 'node:stream/promises'

// The browser talks only to this server, which forwards /api calls to FastAPI.
// Same origin means no CORS setup, and the session cookie can be SameSite=Strict.
//
// Node streams are used instead of proxyRequest because they wait for the backend
// to keep up. proxyRequest held a whole 258 MB upload in memory, even with streamRequest.
export default defineEventHandler(async (event) => {
  const { req, res } = event.node
  const target = new URL(useRuntimeConfig(event).apiBase)
  event._handled = true // this handler writes the response itself

  await new Promise<void>((resolve) => {
    const upstream = request(
      {
        hostname: target.hostname,
        port: target.port,
        method: req.method,
        path: req.originalUrl ?? req.url,
        // The backend limits visitors by address, so this always replaces what the browser sent.
        headers: { ...req.headers, host: target.host, 'x-portal-client': req.socket.remoteAddress ?? '' },
      },
      (response) => {
        res.writeHead(response.statusCode ?? 502, response.headers)
        pipeline(response, res).catch(() => res.destroy()).finally(resolve)
      },
    )
    upstream.on('error', () => {
      if (!res.headersSent) {
        res.writeHead(502, { 'content-type': 'application/json' })
        res.end(JSON.stringify({ error: { code: 'backend_unreachable', message: 'The service is temporarily unavailable.' } }))
      }
      resolve()
    })
    res.on('close', () => upstream.destroy()) // the browser went away
    req.pipe(upstream)
  })
})
