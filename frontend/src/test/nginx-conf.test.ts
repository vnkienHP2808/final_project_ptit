import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { MAX_CHAT_FILE_BYTES } from '@/app/pages/assistant/chat-file'
import { MAX_LEGAL_FILE_MB } from '@/app/pages/legal/legal.constant'
import { IMPORT_PREVIEW_TIMEOUT_MS } from '@/shared/services/product.service'

// Hợp đồng AI P0.4: POST /ai/chat được chờ 65 s; nginx mặc định cắt ở 60 s nên cần khối riêng cho /api/ai/chat
const conf = readFileSync(join(__dirname, '..', '..', 'nginx.conf'), 'utf8')

const UPLOADS = '~ ^/api/(products|employees|ai/documents)(/|$)'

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

it('nginx lets /api/ai/chat/{id}/files take the largest file the assistant accepts', () => {
  // mặc định nginx nhận tối đa 1 MB: đính kèm file 2 MB ở Trợ lý bị 413 dù FE và AI nhận tới 10 MB
  const limit = Number(/client_max_body_size (\d+)m;/.exec(block('/api/ai/chat')!)?.[1])
  expect(limit * 1024 * 1024).toBeGreaterThan(MAX_CHAT_FILE_BYTES)
})

it('nginx lets the other upload pages send the largest file they accept', () => {
  // ảnh sản phẩm, hợp đồng và ảnh nhân viên (5 MB mỗi tệp), văn bản luật (20 MB): mặc định nginx chặn từ 1 MB
  const upload = block(UPLOADS)
  expect(upload).not.toBeNull()
  const paths = new RegExp(UPLOADS.slice(2))
  for (const path of [
    'products',
    'products/7',
    'employees',
    'employees/7/contract',
    'ai/documents/upload',
    'ai/documents/a/versions'
  ])
    expect(`/api/${path}`).toMatch(paths)
  for (const path of ['ai/chat', 'product-categories', 'invoices']) expect(`/api/${path}`).not.toMatch(paths)
  const limit = Number(/client_max_body_size ([0-9]+)m;/.exec(upload!)?.[1])
  expect(limit).toBeGreaterThan(MAX_LEGAL_FILE_MB)
  // Java chờ AI nhận file tới 60 s, nginx phải chờ lâu hơn
  expect(upload).toMatch(/proxy_read_timeout 70s;/)
  const same = (body: string) =>
    directives(body).filter((d) => !d.startsWith('proxy_pass') && !d.startsWith('proxy_read_timeout'))
  expect(same(upload!)).toEqual(same(block('/api')!))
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

it('nginx lets /api/products/import-preview take a 10 MB phone photo and wait as long as the FE does (Đợt 4)', () => {
  // mặc định nginx nhận tối đa 1 MB và chờ đọc 60 s: ảnh điện thoại trên 1 MB bị 413, AI đọc ảnh chậm bị 504
  const api = block('/api')
  const preview = block('= /api/products/import-preview')
  expect(preview).not.toBeNull()
  expect(preview).toMatch(/proxy_pass http:\/\/backend:8080\/api\/products\/import-preview;/)
  expect(preview).toMatch(/client_max_body_size 11m;/)
  const wait = Number(/proxy_read_timeout (\d+)s;/.exec(preview!)?.[1])
  expect(wait * 1000).toBeGreaterThan(IMPORT_PREVIEW_TIMEOUT_MS)
  const same = (body: string) =>
    directives(body).filter((d) => !d.startsWith('proxy_pass') && !d.startsWith('proxy_read_timeout'))
  expect(same(preview!)).toEqual(same(api!))
  // các API khác giữ giới hạn mặc định
  expect(api).not.toMatch(/client_max_body_size/)
})
