import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate, useParams, useSearchParams } from 'react-router-dom'
import {
  Alert,
  Button,
  IconButton,
  SearchInput,
  SidePanel,
  Skeleton,
  StateView,
  useToast
} from '@/shared/design-system'
import { useAssistantPanel } from '@/app/layout/assistant-panel/assistant-panel.context'
import legalService from '@/shared/services/legal.service'
import { CHUNK_STATUS_LABELS } from '@/app/pages/legal/legal.constant'
import { legalErrorMessage } from '@/app/pages/legal/legal.util'
import ReaderInfo from './components/reader-info'
import ReaderPaper, { type BlockMarks } from './components/reader-paper'
import { RelationsDrawer, TocDrawer } from './components/reader-drawers'
import { useAppendixText, useLegalReading } from './hooks/use-legal-reading'
import { articleAnchor, findMatches } from './legal-reader.util'

type Drawer = 'toc' | 'relations' | 'info' | null

/** Tên file tải về: số hiệu bỏ ký tự không hợp lệ trong tên file ("126/2020/NĐ-CP" → "126-2020-NĐ-CP.pdf") */
const fileName = (number: string, ext: string | null) => `${number.replace(/[\\/:*?"<>|]+/g, '-')}.${ext || 'bin'}`

/** Link cũ từ trích dẫn: /legal/read?number=<số hiệu>&chunk=<id> → tìm văn bản rồi thay URL */
const useNumberLookup = (number: string | null, chunk: string | null) => {
  const navigate = useNavigate()
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    if (!number) return
    let cancelled = false
    legalService
      .list({ q: number, size: 10 })
      .then(({ data }) => {
        if (cancelled) return
        const key = (s: string) => s.normalize('NFC').replace(/\s+/g, '').toLowerCase()
        const found = data.items.find((d) => key(d.document_number) === key(number))
        if (found)
          navigate(`/legal/read/${found.document_id}${chunk ? `?chunk=${encodeURIComponent(chunk)}` : ''}`, {
            replace: true
          })
        else setError(`Không tìm thấy văn bản ${number} trong kho.`)
      })
      .catch((e) => !cancelled && setError(legalErrorMessage(e)))
    return () => {
      cancelled = true
    }
  }, [number, chunk, navigate])
  return error
}

/**
 * Trang đọc toàn văn một văn bản trong Kho luật (theo bố cục vietlaw): tờ giấy văn bản, mục lục, quan hệ, tìm trong
 * văn bản, phụ lục tải khi mở, cột thông tin. `?chunk=` (từ trích dẫn của Trợ lý) cuộn tới và tô đoạn được trích.
 */
const LegalReaderPage = () => {
  const { documentId = null } = useParams()
  const [params, setParams] = useSearchParams()
  const navigate = useNavigate()
  const toast = useToast()
  const assistant = useAssistantPanel()
  const versionId = params.get('version')
  const chunkId = params.get('chunk')
  const lookupError = useNumberLookup(documentId ? null : params.get('number'), chunkId)
  const { data, isLoading, error, reload } = useLegalReading(documentId, versionId, chunkId)

  const [appendixId, setAppendixId] = useState<string | null>(null)
  const [drawer, setDrawer] = useState<Drawer>(null)
  const [query, setQuery] = useState('')
  const [current, setCurrent] = useState(0)
  const [downloading, setDownloading] = useState(false)
  const scrolledFor = useRef<string | null>(null)

  const appendix = data?.appendices.find((a) => a.chunk_id === appendixId) ?? null
  const appendixText = useAppendixText(documentId, appendix?.chunk_id ?? null)

  // Văn bản khác: về văn bản chính, xóa ô tìm
  useEffect(() => {
    setAppendixId(null)
    setQuery('')
    setDrawer(null)
  }, [documentId])

  // Đoạn trích dẫn nằm trong phụ lục: mở phụ lục đó
  const focus = data?.focus ?? null
  useEffect(() => {
    if (focus?.block_chunk_id && data?.appendices.some((a) => a.chunk_id === focus.block_chunk_id))
      setAppendixId(focus.block_chunk_id)
  }, [focus, data])

  const links = useMemo(
    () => ({
      articlePaths: new Set(
        (data?.blocks ?? []).filter((b) => b.kind === 'article' && b.path).map((b) => b.path as string)
      ),
      references: data?.references ?? {},
      ownNumber: data?.document.document_number ?? ''
    }),
    [data]
  )

  // Các khối đang hiện trên tờ giấy (văn bản chính hoặc một phụ lục) để tìm và tô
  const visible = useMemo(() => {
    if (!data) return []
    if (appendix) return [{ id: appendix.chunk_id, content: appendixText.text ?? '' }]
    return data.blocks
      .map((b, i) => ({ id: b.chunk_id ?? `b${i}`, content: b.content ?? '', kind: b.kind }))
      .filter((b) => b.kind === 'article' || b.kind === 'text')
  }, [data, appendix, appendixText.text])

  const matches = useMemo(
    () => visible.flatMap((b) => findMatches(b.content, query).map(([start, end]) => ({ block: b.id, start, end }))),
    [visible, query]
  )
  useEffect(() => setCurrent(0), [query, appendixId])

  const marks = useMemo(() => {
    const out: BlockMarks = {}
    const add = (block: string, start: number, end: number, mark: 'focus' | 'match' | 'current') =>
      (out[block] ??= []).push({ start, end, mark })
    if (focus?.block_chunk_id && focus.start != null && focus.end != null)
      add(focus.block_chunk_id, focus.start, focus.end, 'focus')
    matches.forEach((m, i) => add(m.block, m.start, m.end, i === current ? 'current' : 'match'))
    return out
  }, [focus, matches, current])

  const scrollTo = useCallback((id: string) => {
    document.getElementById(id)?.scrollIntoView?.({ behavior: 'smooth', block: 'start' })
  }, [])
  const goArticle = useCallback(
    (path: string) => {
      setAppendixId(null)
      // Chờ tờ giấy đổi về văn bản chính rồi mới cuộn
      requestAnimationFrame(() => scrollTo(articleAnchor(path)))
    },
    [scrollTo]
  )

  // Mở từ trích dẫn: cuộn tới đoạn được tô một lần cho mỗi lần tải
  useEffect(() => {
    if (!data || !focus?.block_chunk_id) return
    const key = `${focus.chunk_id}:${data.version.version_id}`
    if (scrolledFor.current === key) return
    const timer = window.setTimeout(() => {
      const el =
        document.querySelector('.legal-paper mark.is-focus') ??
        document.querySelector(`[data-block="${focus.block_chunk_id}"]`) ??
        document.getElementById(`block-${focus.block_chunk_id}`)
      if (!el) return
      el.scrollIntoView?.({ behavior: 'smooth', block: 'center' })
      scrolledFor.current = key
    }, 50)
    return () => window.clearTimeout(timer)
  }, [data, focus, appendixText.text])

  // Kết quả tìm đang chọn: cuộn tới
  useEffect(() => {
    if (!matches.length) return
    const timer = window.setTimeout(
      () => document.querySelector('.legal-paper mark[data-current]')?.scrollIntoView?.({ block: 'center' }),
      0
    )
    return () => window.clearTimeout(timer)
  }, [current, matches])

  const step = (delta: number) => matches.length && setCurrent((c) => (c + delta + matches.length) % matches.length)

  const download = async () => {
    if (!data) return
    setDownloading(true)
    try {
      const { data: blob } = await legalService.originalFile(data.document.document_id, data.version.version_id)
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = fileName(data.document.document_number, data.version.file_ext)
      a.click()
      URL.revokeObjectURL(url)
    } catch (e) {
      toast.danger(legalErrorMessage(e))
    } finally {
      setDownloading(false)
    }
  }

  const ask = assistant && data ? () => assistant.openWithDraft(`Theo ${data.document.document_number}, `) : null
  const manage = () => data && navigate(`/legal?doc=${data.document.document_id}`)

  if (!documentId)
    return lookupError ? (
      <StateView kind='empty' title='Không tìm thấy văn bản' description={lookupError} />
    ) : (
      <Skeleton lines={8} />
    )

  const back = (
    <Button variant='ghost' icon='left' onClick={() => navigate('/legal')}>
      Kho luật
    </Button>
  )

  if (error && !data)
    return (
      <div className='legal-reader'>
        <div>{back}</div>
        <StateView
          kind='error'
          title='Không mở được văn bản'
          description={error}
          actions={<Button onClick={reload}>Thử lại</Button>}
        />
      </div>
    )

  const notActive = data && !data.version.is_active
  const otherVersion = focus && !focus.block_chunk_id

  return (
    <div className='legal-reader'>
      <div className='legal-reader__toolbar'>
        {back}
        <span className='bg-border-subtle mx-1 hidden h-5 w-px sm:block' />
        <Button variant='secondary' size='sm' icon='unordered-list' disabled={!data} onClick={() => setDrawer('toc')}>
          Cấu trúc
        </Button>
        <Button variant='secondary' size='sm' icon='link' disabled={!data} onClick={() => setDrawer('relations')}>
          Quan hệ
        </Button>
        <Button
          variant='secondary'
          size='sm'
          icon='info-circle'
          className='legal-reader__info-toggle'
          disabled={!data}
          onClick={() => setDrawer('info')}
        >
          Thông tin
        </Button>
        <div className='ml-auto flex min-w-0 items-center gap-1'>
          <div className='w-56 max-w-[60vw]'>
            <SearchInput
              size='sm'
              value={query}
              onChange={setQuery}
              onSearch={() => step(1)}
              placeholder='Tìm trong văn bản'
              aria-label='Tìm trong văn bản'
            />
          </div>
          {query.trim().length >= 2 && (
            <>
              <span className='text-text-muted min-w-14 text-center text-xs' aria-live='polite'>
                {matches.length ? `${current + 1}/${matches.length}` : '0 kết quả'}
              </span>
              <IconButton
                icon='up'
                label='Kết quả trước'
                size='sm'
                disabled={!matches.length}
                onClick={() => step(-1)}
              />
              <IconButton
                icon='down'
                label='Kết quả sau'
                size='sm'
                disabled={!matches.length}
                onClick={() => step(1)}
              />
            </>
          )}
        </div>
      </div>

      {notActive && data && (
        <Alert
          tone='warning'
          actions={
            <Button size='sm' onClick={() => setParams({})}>
              Về bản đang dùng
            </Button>
          }
        >
          Bạn đang xem {data.version.review_status === 'published' ? 'bản cũ' : 'bản nháp'} (bản{' '}
          {data.version.version_no}), không phải bản trợ lý đang dùng.
        </Alert>
      )}
      {otherVersion && focus && (
        <Alert tone='info'>
          Đoạn được trích dẫn thuộc một phiên bản khác của văn bản ({CHUNK_STATUS_LABELS[focus.status]}
          {focus.replaced_by ? ', đã được thay bởi đoạn mới' : ''}). Trang đang hiện bản đang dùng.
        </Alert>
      )}

      <div className='legal-reader__body'>
        <div className='legal-reader__stage'>
          {!data || (isLoading && !data) ? (
            <div className='legal-paper'>
              <Skeleton lines={18} />
            </div>
          ) : (
            <ReaderPaper
              data={data}
              appendix={appendix}
              appendixText={appendixText.text}
              appendixLoading={appendixText.isLoading}
              appendixError={appendixText.error}
              marks={marks}
              focusedBlock={focus?.start == null ? (focus?.block_chunk_id ?? null) : null}
              links={links}
              onArticleLink={goArticle}
            />
          )}
          {data && (
            <div className='legal-reader__switch' role='group' aria-label='Phần văn bản'>
              <button type='button' aria-pressed={!appendix} onClick={() => setAppendixId(null)}>
                Văn bản chính
              </button>
              {data.appendices.length > 0 && (
                <button
                  type='button'
                  aria-pressed={!!appendix}
                  onClick={() => (appendix ? setDrawer('toc') : setAppendixId(data.appendices[0].chunk_id))}
                  title={appendix ? 'Chọn phụ lục khác trong Cấu trúc' : undefined}
                >
                  {appendix ? appendix.label : `Phụ lục (${data.appendices.length})`}
                </button>
              )}
              <button type='button' aria-pressed={false} disabled={downloading} onClick={download}>
                Văn bản gốc
              </button>
            </div>
          )}
        </div>
        <aside className='legal-reader__info' aria-label='Thông tin văn bản'>
          {data ? (
            <ReaderInfo data={data} downloading={downloading} onDownload={download} onAsk={ask} onManage={manage} />
          ) : (
            <Skeleton lines={10} />
          )}
        </aside>
      </div>

      {data && drawer === 'toc' && (
        <TocDrawer data={data} onClose={() => setDrawer(null)} onArticle={goArticle} onAppendix={setAppendixId} />
      )}
      {data && drawer === 'relations' && <RelationsDrawer data={data} onClose={() => setDrawer(null)} />}
      {data && drawer === 'info' && (
        <SidePanel overlay title='Thông tin văn bản' onClose={() => setDrawer(null)} width={360}>
          <ReaderInfo data={data} downloading={downloading} onDownload={download} onAsk={ask} onManage={manage} />
        </SidePanel>
      )}
    </div>
  )
}

export default LegalReaderPage
