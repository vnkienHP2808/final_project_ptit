import { readFileSync } from 'node:fs'
import { join } from 'node:path'

// Hợp đồng AI P0.4: POST /ai/chat được chờ 65 s; nginx mặc định cắt ở 60 s nên cần khối riêng cho /api/ai/chat
const conf = readFileSync(join(__dirname, '..', '..', 'nginx.conf'), 'utf8')

const block = (location: string) => {
  const start = conf.indexOf(`location ${location} {`)
  if (start < 0) return null
  return conf.slice(start, conf.indexOf('}', start) + 1)
}

const directives = (body: string) =>
  body
    .split('\n')
    .map((l) => l.trim())
    .filter((l) => l.startsWith('proxy_'))

it('nginx gives /api/ai/chat a 70 s read timeout and otherwise proxies it like /api (review 7)', () => {
  const api = block('/api')
  const chat = block('/api/ai/chat')
  expect(api).not.toBeNull()
  expect(chat).not.toBeNull()
  expect(chat).toMatch(/proxy_read_timeout 70s;/)
  expect(chat).toMatch(/proxy_pass http:\/\/backend:8080\/api\/ai\/chat;/)
  // Các header và phiên bản HTTP giống /api
  const shared = directives(api!).filter((d) => !d.startsWith('proxy_pass'))
  const chatShared = directives(chat!).filter((d) => !d.startsWith('proxy_pass') && !d.startsWith('proxy_read_timeout'))
  expect(chatShared).toEqual(shared)
  // Chỉ sửa đúng khối chat: /api giữ timeout mặc định
  expect(api).not.toMatch(/proxy_read_timeout/)
})

it('nginx passes /api/ai/chat/stream through unbuffered, otherwise like /api/ai/chat', () => {
  const chat = block('/api/ai/chat')
  const stream = block('/api/ai/chat/stream')
  expect(stream).not.toBeNull()
  expect(stream).toMatch(/proxy_pass http:\/\/backend:8080\/api\/ai\/chat\/stream;/)
  expect(stream).toMatch(/proxy_buffering off;/)
  expect(stream).toMatch(/proxy_cache off;/)
  const same = (body: string) => directives(body).filter((d) => !d.startsWith('proxy_pass'))
  expect(same(stream!).filter((d) => d !== 'proxy_buffering off;' && d !== 'proxy_cache off;')).toEqual(same(chat!))
})
