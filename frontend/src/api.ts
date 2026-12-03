let token = ''
let baseUrl = ''
export async function initializeTransport() {
  if (window.proseDesktop) {
    const boot = await window.proseDesktop.bootstrap()
    token = boot.token
    baseUrl = boot.baseUrl.replace(/\/$/, '')
    return
  }
  const hash = new URLSearchParams(location.hash.replace(/^#/, ''))
  const supplied = hash.get('token') || hash.get('prose_token')
  if (supplied) {
    token = supplied
    sessionStorage.setItem('proselab.launchToken', token)
    history.replaceState(null, '', location.pathname + location.search)
  } else token = sessionStorage.getItem('proselab.launchToken') || ''
}
export function setLaunchToken(value: string) {
  token = value.trim()
  sessionStorage.setItem('proselab.launchToken', token)
}
export function hasLaunchToken() {
  return Boolean(token)
}
export class APIError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message)
  }
}
export async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers)
  if (token) headers.set('X-Prose-Token', token)
  if (options.body && !(options.body instanceof FormData))
    headers.set('Content-Type', 'application/json')
  let response: Response
  try {
    response = await fetch(baseUrl + path, { ...options, headers, credentials: 'same-origin' })
  } catch {
    throw new APIError('The local service is not reachable. Start Arche-writing and try again.', 0)
  }
  if (!response.ok) {
    let detail = ''
    try {
      const data = await response.json()
      detail = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail || data)
    } catch {
      detail = response.statusText
    }
    throw new APIError(detail || `Request failed (${response.status}).`, response.status)
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}
export const json = (method: string, body?: unknown): RequestInit => ({
  method,
  body: body === undefined ? undefined : JSON.stringify(body),
})
export async function download(path: string, fallback: string) {
  const headers = new Headers()
  if (token) headers.set('X-Prose-Token', token)
  const response = await fetch(baseUrl + path, { headers, credentials: 'same-origin' })
  if (!response.ok) {
    let detail = 'Download failed.'
    try {
      const r = await response.json()
      detail = r.detail || detail
    } catch {}
    throw new APIError(detail, response.status)
  }
  const disposition = response.headers.get('content-disposition') || ''
  const name =
    disposition.match(/filename\*=UTF-8''([^;]+)/i)?.[1] ||
    disposition.match(/filename="([^"]+)"/i)?.[1] ||
    fallback
  const blob = await response.blob()
  const href = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = href
  link.download = decodeURIComponent(name).replace(/[\\/]/g, '_')
  link.click()
  setTimeout(() => URL.revokeObjectURL(href), 1000)
}
