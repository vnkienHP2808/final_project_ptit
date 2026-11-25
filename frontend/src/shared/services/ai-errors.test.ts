import { AxiosError, AxiosHeaders, type AxiosResponse } from 'axios'
import { AI_ERROR_MESSAGES, AI_GENERIC_ERROR, describeAiError } from './ai-errors'

const axiosError = (status: number, data: unknown) => {
  const config = { headers: new AxiosHeaders(), url: '/ai/chat' }
  const response = { status, data, headers: {}, config, statusText: '' } as AxiosResponse
  return new AxiosError('Request failed', 'ERR_BAD_RESPONSE', config, null, response)
}

it('maps known contract codes to Vietnamese messages', () => {
  const e = describeAiError(axiosError(409, { code: 'session_busy', detail: 'Session is busy' }))
  expect(e).toMatchObject({ kind: 'busy', code: 'session_busy', status: 409 })
  expect(e.message).toBe(AI_ERROR_MESSAGES.session_busy)
  expect(e.message).not.toMatch(/busy/i)
})

it('409 request_in_progress is its own kind', () => {
  const e = describeAiError(axiosError(409, { code: 'request_in_progress', detail: 'x' }))
  expect(e.kind).toBe('in_progress')
  expect(e.message).toBe(AI_ERROR_MESSAGES.request_in_progress)
})

it('an axios timeout and a 504 from the proxy are both "timeout"', () => {
  const t = new AxiosError('timeout of 65000ms exceeded', 'ECONNABORTED', { headers: new AxiosHeaders() })
  expect(describeAiError(t).kind).toBe('timeout')
  expect(describeAiError(new AxiosError('t', 'ETIMEDOUT', { headers: new AxiosHeaders() })).kind).toBe('timeout')
  expect(describeAiError(axiosError(504, { code: 'ai_timeout', detail: 'AI service xử lý quá lâu' })).kind).toBe(
    'timeout'
  )
})

it('404 with the AI body is "not_found"; 404 without it means the proxy is not deployed', () => {
  expect(describeAiError(axiosError(404, { code: 'not_found', detail: 'Session not found' })).kind).toBe('not_found')
  const missing = describeAiError(axiosError(404, { timestamp: 'x', status: 404, error: 'Not Found', path: '/api/ai' }))
  expect(missing.kind).toBe('proxy_missing')
  expect(describeAiError(axiosError(404, '')).kind).toBe('proxy_missing')
})

it('unknown code falls back to the server detail when it is a string', () => {
  const e = describeAiError(axiosError(409, { code: 'brand_new_code', detail: 'Chi tiết từ máy chủ' }))
  expect(e).toMatchObject({ kind: 'other', code: 'brand_new_code', message: 'Chi tiết từ máy chủ' })
})

it('unknown code with an array detail uses the generic message', () => {
  const e = describeAiError(axiosError(418, { code: 'teapot', detail: [{ msg: 'x' }] }))
  expect(e.message).toBe(AI_GENERIC_ERROR)
})

it('422 invalid_input uses the mapped message even though detail is an array', () => {
  const e = describeAiError(axiosError(422, { code: 'invalid_input', detail: [{ type: 'string_too_short' }] }))
  expect(e.message).toBe(AI_ERROR_MESSAGES.invalid_input)
})

it('no response at all is a network error; non-axios errors are generic', () => {
  const net = new AxiosError('Network Error', 'ERR_NETWORK', { headers: new AxiosHeaders() })
  expect(describeAiError(net)).toMatchObject({ kind: 'network' })
  expect(describeAiError(new Error('boom'))).toMatchObject({ kind: 'other', message: AI_GENERIC_ERROR })
})

it('every mapped message is Vietnamese prose without exclamation marks', () => {
  for (const m of Object.values(AI_ERROR_MESSAGES)) {
    expect(m).not.toContain('!')
    expect(m.length).toBeGreaterThan(10)
  }
})
