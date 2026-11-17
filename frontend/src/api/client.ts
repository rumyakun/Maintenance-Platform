import { InvalidResponse, parseResponse, type Operation, type ResponseEnvelope } from './contracts'

const paths = {
  start: '/api/v1/sessions/start', operate: '/api/v1/session-operations', end: '/api/v1/sessions/end',
} as const
export class TransportFailure extends Error {
  constructor() { super('API_RESULT_UNCERTAIN') }
}
export interface ApiResult { status: number; response: ResponseEnvelope }
export type Sender = (operation: Operation, body: string) => Promise<ApiResult>
export function createSender(fetcher: typeof fetch = (...args) => fetch(...args)): Sender {
  return async (operation, body) => {
    const controller = new AbortController()
    const timeout = setTimeout(() => controller.abort(), 25000)
    try {
      let response: Response
      try {
        response = await fetcher(operation === 'start_session' ? paths.start : operation === 'end_session' ? paths.end : paths.operate, {
          method: 'POST', headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
          credentials: 'omit', cache: 'no-store', redirect: 'error', signal: controller.signal, body,
        })
      } catch { throw new TransportFailure() }
      if (!response.headers.get('content-type')?.includes('application/json')) throw new InvalidResponse()
      let value: unknown
      try { value = await response.json() } catch { throw new InvalidResponse() }
      const parsed = parseResponse(value)
      if ((response.ok && parsed.error !== null) || (!response.ok && parsed.error === null)) throw new InvalidResponse()
      return { status: response.status, response: parsed }
    } finally { clearTimeout(timeout) }
  }
}
