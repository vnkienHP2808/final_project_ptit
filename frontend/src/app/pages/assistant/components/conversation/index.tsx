import { useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { useNavigate } from 'react-router-dom'
import { AuthContext } from '@/shared/context/AuthContext'
import {
  AIMessage,
  AIPanel,
  Alert,
  AnswerDetails,
  AssistantMascot,
  Button,
  ClarificationCard,
  Composer,
  ContextChip,
  Dialog,
  formatDateText,
  Icon,
  LimitationNote,
  StarterPrompts,
  StateView,
  stripEmptyFill,
  Textarea,
  ThinkingPanel,
  TypingIndicator,
  useToast,
  type CitationItem,
  type StarterPrompt
} from '@/shared/design-system'
import type { MemoryItem, ProductRef } from '@/shared/types/ai.type'
import type { AssistantTurn, CitationGroup, ContextProduct, ThreadItem } from '../../assistant.type'
import type { InjectedProducts } from '@/app/layout/assistant-panel/assistant-panel.context'
import { MAX_CONTEXT_PRODUCTS } from '../../assistant.util'
import { addressText, groupCitations, stageLabel, thinkingSteps, worthShowing } from '../../assistant.util'
import { useAssistantChat } from '../../hooks/use-assistant-chat'
import { useAssistantMemory } from '../../hooks/use-assistant-memory'
import MemoryChips from '../memory-chips'
import MemoryDialog from '../memory-dialog'
import { useCompanyProfile } from '../../hooks/use-company-profile'
import { useTextReveal } from '../../hooks/use-text-reveal'
import AnswerText from '../answer-text'
import CitationPanel from '../citation-panel'
import ProductPicker from '../product-picker'

interface RevealingAnswerProps {
  text: string
  active: boolean
  onGrow: () => void
  children: (shown: string, done: boolean, finish: () => void) => ReactNode
}

/** Câu trả lời vừa tới hiện dần từng chữ (đã kiểm tra xong, chỉ là hiệu ứng); nguồn, thẻ hỏi lại hiện khi chữ xong */
const RevealingAnswer = ({ text, active, onGrow, children }: RevealingAnswerProps) => {
  const { shown, done, finish } = useTextReveal(text, active)
  const grow = useRef(onGrow)
  grow.current = onGrow
  useEffect(() => {
    if (active) grow.current()
  }, [active, shown.length, done])
  return <>{children(shown, done, finish)}</>
}

const PAGE_STARTERS: StarterPrompt[] = [
  {
    title: 'Ước tính thuế TNDN năm 2026',
    hint: 'Thuế suất theo doanh thu năm',
    icon: 'calculator',
    question: 'Doanh nghiệp nhỏ nộp thuế thu nhập doanh nghiệp năm 2026 theo thuế suất nào?'
  },
  {
    title: 'Kiểm tra mức thuế VAT',
    hint: 'Hàng hóa nào được giảm thuế GTGT',
    icon: 'percentage',
    question: 'Những mặt hàng nào đang được giảm thuế GTGT xuống 8%?'
  },
  {
    title: 'Hóa đơn trả hàng',
    hint: 'Khi nào phải lập hóa đơn điều chỉnh',
    icon: 'file-text',
    question: 'Khách trả hàng thì hóa đơn xử lý thế nào?'
  },
  {
    title: 'Chi phí được trừ',
    hint: 'Điều kiện chứng từ để tính vào chi phí',
    icon: 'account-book',
    question: 'Chi phí điện nước thuê nhà có được tính vào chi phí được trừ không?'
  }
]

// Việc học nền sau câu trả lời mất vài giây (một lượt model rẻ): tải lại bộ nhớ lần nữa sau ngần này
const LEARN_RECHECK_MS = 6000

// Khoảng cách tới cuối khung (px) còn coi là "đang ở cuối": chữ hiện dần chỉ kéo khung theo khi người dùng ở đây
const FOLLOW_GAP_PX = 160

// Trạng thái không cần đánh giá đúng/sai: đang hỏi lại, ngoài phạm vi, lỗi pipeline
const NO_FEEDBACK = new Set(['needs_clarification', 'out_of_scope', 'error'])

interface AssistantConversationProps {
  variant: 'page' | 'panel'
  toolbar?: ReactNode
  sessionId: string
  /** false khi phiên vừa tạo ở FE */
  loadHistory: boolean
  /** Tăng lên thì tải lại phiên đang mở */
  reloadSignal?: number
  /** Sản phẩm gửi từ ngoài vào (panel mở từ trang chi tiết); key đổi thì gộp vào ngữ cảnh */
  injectedProducts?: InjectedProducts
  onSent?: (sessionId: string) => void
  onSettled?: () => void
  onUnavailable?: () => void
  onClose?: () => void
  onExpand?: () => void
  /** Tăng lên thì mở hộp "Trợ lý nhớ gì về tôi" (nút ở thanh lịch sử của trang Trợ lý) */
  memoryOpenSignal?: number
  /** Mở một cuộc trò chuyện cũ (từ "Dùng ký ức"); chỉ trang Trợ lý có */
  onOpenSession?: (sessionId: string) => void
}

const productRefLabel = (p: ProductRef) => (p.skus[0] ? `${p.name} · ${p.skus[0]}` : p.name)

/** Lõi hội thoại dùng chung cho trang Trợ lý (variant page) và panel phải (variant panel) */
const AssistantConversation = ({
  variant,
  toolbar,
  sessionId,
  loadHistory,
  reloadSignal,
  injectedProducts,
  onSent,
  onSettled,
  onUnavailable,
  onClose,
  onExpand,
  memoryOpenSignal = 0,
  onOpenSession
}: AssistantConversationProps) => {
  const toast = useToast()
  // Hồ sơ thuế của công ty: chỉ hiển thị; chủ doanh nghiệp/quản trị khai ở trang Doanh nghiệp
  const company = useCompanyProfile()
  const { user } = useContext(AuthContext) ?? {}
  const canEditCompany = Boolean(user?.roles.some((r) => r === 'OWNER' || r === 'ADMIN'))
  const navigate = useNavigate()
  const [products, setProducts] = useState<ContextProduct[]>([])
  const [source, setSource] = useState<CitationGroup | null>(null)
  const endRef = useRef<HTMLDivElement>(null)
  // Nội dung ô chat: "Điền vào ô chat" chèn mẫu số liệu vào đây (spec 2026-11-16-ai-answer-compact §4.4)
  const [draft, setDraft] = useState('')
  const inputRef = useRef<HTMLTextAreaElement>(null)

  const productIds = useMemo(() => products.map((p) => p.id), [products])
  // Bộ nhớ của tài khoản: cách xưng hô trên các chữ cố định; tải lại sau mỗi câu trả lời (xưng hô có thể vừa đổi)
  const memory = useAssistantMemory()
  const say = (text: string) => addressText(text, memory.overview?.address)
  // Trò chuyện tạm (như Temporary Chat/Incognito): không dùng, không tạo bộ nhớ
  const [temporary, setTemporary] = useState(false)
  const [memoryOpen, setMemoryOpen] = useState(false)
  // Điều trợ lý tự học ngầm sau từng câu trả lời (key của lượt trả lời -> các mục mới)
  const [learned, setLearned] = useState<Record<string, MemoryItem[]>>({})
  const lastTurnKey = useRef<string | null>(null)
  const learnTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined)
  useEffect(() => () => clearTimeout(learnTimer.current), [])
  useEffect(() => {
    if (memoryOpenSignal > 0) {
      void memory.reload()
      setMemoryOpen(true)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [memoryOpenSignal])
  const noteLearned = (items: MemoryItem[]) => {
    const key = lastTurnKey.current
    if (!key || !items.length) return
    setLearned((map) => ({ ...map, [key]: [...(map[key] ?? []), ...items] }))
  }
  const chat = useAssistantChat({
    sessionId,
    loadHistory,
    productIds,
    reloadSignal,
    onSent,
    onSettled: () => {
      // Việc học chạy nền sau câu trả lời: tải lại ngay và sau vài giây để thấy điều vừa học
      void memory.reload().then(noteLearned)
      clearTimeout(learnTimer.current)
      learnTimer.current = setTimeout(() => void memory.reload().then(noteLearned), LEARN_RECHECK_MS)
      onSettled?.()
    },
    onUnavailable,
    temporary
  })
  useEffect(() => {
    const last = [...chat.items].reverse().find((it) => it.kind === 'assistant')
    lastTurnKey.current = last ? last.key : null
  }, [chat.items])
  // "Cần xem lại": hỏi thêm sai ở đâu (không bắt buộc); ghi chú giúp trợ lý nhớ để lần sau trả lời đúng ý
  const [reviewing, setReviewing] = useState<string | null>(null)
  const [reviewNote, setReviewNote] = useState('')

  useEffect(() => {
    setSource(null)
    setDraft('')
  }, [sessionId])
  // Chỉ gộp khi có yêu cầu mới (key tăng); ref giữ danh sách mới nhất mà không làm effect chạy lại
  const injectedRef = useRef(injectedProducts)
  injectedRef.current = injectedProducts
  const injectedKey = injectedProducts?.key ?? 0
  useEffect(() => {
    const items = injectedRef.current?.items ?? []
    const injectedDraft = injectedRef.current?.draft
    if (injectedKey > 0 && injectedDraft) setDraft(injectedDraft)
    if (injectedKey === 0 || items.length === 0) return
    // Gộp vào ngữ cảnh đang có: bỏ trùng, giữ tối đa MAX_CONTEXT_PRODUCTS như ô chọn sản phẩm
    setProducts((list) => {
      const added = items.filter((p) => !list.some((x) => x.id === p.id))
      return [...list, ...added].slice(0, MAX_CONTEXT_PRODUCTS)
    })
  }, [injectedKey])
  const scrollToEnd = () => endRef.current?.scrollIntoView?.({ block: 'end' })
  /** Chữ đang hiện dần: chỉ cuộn theo khi người dùng đang ở gần cuối; kéo lên đọc thì không bị giật xuống */
  const followEnd = () => {
    let el = endRef.current?.parentElement ?? null
    while (el && !(/(auto|scroll)/.test(getComputedStyle(el).overflowY) && el.scrollHeight > el.clientHeight)) {
      el = el.parentElement
    }
    if (!el || el.scrollHeight - el.scrollTop - el.clientHeight < FOLLOW_GAP_PX) scrollToEnd()
  }
  useEffect(() => {
    scrollToEnd()
  }, [chat.items.length, chat.busy, chat.thinking?.stages.length])

  const isPage = variant === 'page'
  const businessTitle = company?.configured
    ? [company.business_type_label, company.industry].filter(Boolean).join(' · ')
    : 'Chưa khai loại hình, ngành nghề'

  const contextBar = (
    <div className={'flex w-full flex-wrap items-center gap-2' + (isPage ? ' mx-auto max-w-[760px]' : '')}>
      <span title={canEditCompany ? undefined : 'Chủ doanh nghiệp khai ở trang Doanh nghiệp'}>
        <ContextChip
          compact
          kind='business'
          title={businessTitle}
          changeLabel={company?.configured ? 'Sửa' : 'Khai ở trang Doanh nghiệp'}
          onChange={canEditCompany ? () => navigate('/company') : undefined}
        />
      </span>
      <ContextChip compact kind='period' title={'Áp dụng ngày ' + formatDateText(new Date(), 'date')} />
      {products.map((p) => (
        <ContextChip
          key={p.id}
          compact
          kind='product'
          title={p.name}
          onRemove={() => setProducts((list) => list.filter((x) => x.id !== p.id))}
        />
      ))}
      <ProductPicker
        selected={products}
        onAdd={(p) => setProducts((list) => [...list, { id: p.id, name: p.name }])}
        disabled={chat.busy}
      />
      <button
        type='button'
        className={'sb-tempchat' + (temporary ? ' sb-tempchat--on' : '')}
        aria-pressed={temporary}
        title='Trò chuyện tạm: trợ lý không dùng và không ghi nhớ gì từ các câu hỏi lúc này'
        onClick={() => setTemporary((v) => !v)}
      >
        <Icon name='eye-invisible' size={12} />
        Trò chuyện tạm
      </button>
    </div>
  )

  const copy = async (text: string) => {
    try {
      await navigator.clipboard.writeText(text)
      toast.success('Đã sao chép câu trả lời')
    } catch {
      toast.danger(say('Không sao chép được. Anh/chị hãy chọn và sao chép thủ công.'))
    }
  }

  const feedback = async (messageId: string, isCorrect: boolean, note?: string) => {
    const error = await chat.sendFeedback(messageId, isCorrect, note)
    if (error) toast.danger(error)
    else
      toast.success(
        isCorrect
          ? 'Đã ghi nhận câu trả lời đúng'
          : note?.trim()
            ? 'Đã ghi nhận; trợ lý sẽ nhớ góp ý này và câu trả lời sẽ được xem lại'
            : 'Đã ghi nhận, câu trả lời sẽ được xem lại'
      )
  }

  /** Gửi nội dung ô chat; tin từ mẫu bổ sung số liệu bỏ các dòng chưa điền, không còn dòng nào thì không gửi */
  const submit = (text: string) => {
    const question = stripEmptyFill(text)
    if (!question) {
      toast.info(say('Anh/chị điền ít nhất một số liệu rồi gửi.'))
      return
    }
    setDraft('')
    void chat.send(question)
  }

  const fill = (template: string) => {
    setDraft(template)
    const input = inputRef.current
    if (!input) return
    input.focus()
    // Con trỏ đứng cuối mục đầu tiên của mẫu (dòng thứ hai) để gõ số ngay
    const [lead, first = ''] = template.split('\n')
    const at = lead.length + 1 + first.length
    requestAnimationFrame(() => input.setSelectionRange(at, at))
  }

  /** Câu hỏi của người dùng ngay trước tin trả lời ở vị trí index */
  const questionBefore = (index: number) => {
    for (let i = index - 1; i >= 0; i--) {
      const it = chat.items[i]
      if (it.kind === 'user') return it.text
    }
    return null
  }

  /** product_resolution ambiguous: chọn một sản phẩm thì gắn nó làm ngữ cảnh và hỏi lại câu trước với đúng sản phẩm đó */
  const pickCandidate = (candidate: ProductRef, question: string) => {
    setProducts([{ id: candidate.id, name: candidate.name }])
    void chat.send(question, { productIds: [candidate.id] })
  }

  const renderAssistant = (turn: AssistantTurn, index: number) => {
    const groups = groupCitations(turn.citations, turn.answer)
    const items: CitationItem[] = groups.map((g) => ({
      id: g.key,
      n: g.n,
      document: g.documentNumber ?? 'Văn bản chưa rõ số hiệu',
      location: g.structurePath ?? undefined
    }))
    const clarifying = turn.status === 'needs_clarification' || Boolean(turn.clarification)
    const showFeedback = !turn.status || !NO_FEEDBACK.has(turn.status)
    const matched = turn.productResolution?.status === 'matched' ? turn.productResolution.products : []
    const candidates = turn.productResolution?.status === 'ambiguous' ? turn.productResolution.candidates : []
    const askedBefore = candidates.length > 0 ? questionBefore(index) : null
    const thinking = turn.thinking && (
      <ThinkingPanel
        steps={thinkingSteps(turn.thinking)}
        startedAt={turn.thinking.startedAt}
        endedAt={turn.thinking.endedAt}
      />
    )
    return (
      <RevealingAnswer key={turn.key} text={turn.answer} active={Boolean(turn.reveal)} onGrow={followEnd}>
        {(shown, done, finish) => (
          <AIMessage
            entering={Boolean(turn.reveal)}
            author={turn.author === 'expert' ? 'Chuyên gia' : undefined}
            time={turn.time}
            status={done ? turn.status : undefined}
            thinking={thinking}
            feedback={showFeedback && done}
            feedbackValue={turn.isCorrect}
            feedbackDisabled={chat.feedbackPending === turn.messageId}
            onFeedback={(ok) => {
              if (ok) void feedback(turn.messageId, true)
              else {
                setReviewNote('')
                setReviewing(turn.messageId)
              }
            }}
            onCopy={() => void copy(turn.answer)}
            details={
              done && (
                <>
                  <MemoryChips
                    memory={turn.memory}
                    learned={learned[turn.key]}
                    onUndo={(id) => void memory.remove(id)}
                    onOpenMemory={() => {
                      void memory.reload()
                      setMemoryOpen(true)
                    }}
                    onOpenSession={onOpenSession}
                  />
                  <AnswerDetails
                    caveats={turn.caveats}
                    citations={items}
                    onCitation={(c) => setSource(groups.find((g) => g.key === c.id) ?? null)}
                    compact={!isPage}
                  />
                </>
              )
            }
            extra={
              done && (
                <>
                  {matched.length > 0 && (
                    <ContextChip
                      compact
                      kind='product'
                      title={
                        'Đang đối chiếu: ' +
                        matched.map((p) => p.name + (p.skus[0] ? ` · ${p.skus[0]}` : '')).join(', ')
                      }
                    />
                  )}
                  {clarifying && turn.clarification && (
                    <ClarificationCard
                      question={turn.clarification}
                      options={turn.options.map((o) => ({
                        value: o.choice,
                        label: o.rate ? `${o.choice} (${o.rate})` : o.choice
                      }))}
                      hint={
                        turn.options.length
                          ? 'Chọn một phương án hoặc trả lời trong ô bên dưới.'
                          : say('Anh/chị trả lời trong ô bên dưới để trợ lý tra cứu tiếp.')
                      }
                      onSelect={(v) => void chat.send(v)}
                      onFill={fill}
                      disabled={chat.busy}
                    />
                  )}
                  {askedBefore && (
                    <ClarificationCard
                      title='Chọn sản phẩm'
                      question={
                        candidates.length > 1
                          ? say('Có nhiều sản phẩm khớp. Anh/chị đang hỏi về sản phẩm nào?')
                          : say('Có phải anh/chị đang hỏi về sản phẩm này?')
                      }
                      options={candidates.map((p) => ({ value: String(p.id), label: productRefLabel(p) }))}
                      hint={
                        turn.productResolution?.more_candidates
                          ? 'Còn sản phẩm khác khớp. Nếu chưa thấy, chọn bằng ô "Thêm sản phẩm" rồi hỏi lại.'
                          : 'Chọn một sản phẩm để trợ lý trả lời lại câu hỏi trước.'
                      }
                      onSelect={(v) => {
                        const picked = candidates.find((p) => String(p.id) === v)
                        if (picked) pickCandidate(picked, askedBefore)
                      }}
                      disabled={chat.busy}
                    />
                  )}
                  {turn.status === 'insufficient_evidence' && (
                    <LimitationNote kind='scope' title='Chưa đủ căn cứ để kết luận.' />
                  )}
                  {turn.status === 'out_of_scope' && <LimitationNote kind='scope' />}
                  {turn.needsExpert && <LimitationNote kind='expert' />}
                </>
              )
            }
          >
            {/* Bấm vào câu trả lời đang hiện dần thì hiện hết ngay */}
            <div onClick={done ? undefined : finish}>
              <AnswerText text={shown} citations={groups} onCitation={setSource} caret={!done} />
            </div>
          </AIMessage>
        )}
      </RevealingAnswer>
    )
  }

  const renderItem = (item: ThreadItem, index: number) => {
    if (item.kind === 'user') {
      return (
        <AIMessage key={item.key} role='user' time={item.time}>
          {item.text}
        </AIMessage>
      )
    }
    if (item.kind === 'assistant') return renderAssistant(item, index)
    if (item.tone === 'slow') return <LimitationNote key={item.key} title={item.text} />
    return (
      <Alert key={item.key} tone={item.tone === 'info' ? 'info' : 'danger'}>
        {item.text}
      </Alert>
    )
  }

  const empty = chat.items.length === 0 && !chat.busy && !chat.loading && !chat.loadError

  return (
    <>
      <AIPanel
        variant={variant}
        onClose={onClose}
        onExpand={onExpand}
        // Đang chờ thì không chuyển sang trang (trang tải lại từ server, câu trả lời đang chờ sẽ bị mất)
        expandDisabled={chat.busy}
        context={toolbar ? <div className='app-assistant-context'>{toolbar}{contextBar}</div> : contextBar}
        composer={
          <div className={isPage ? 'mx-auto max-w-[760px]' : undefined}>
            <Composer
              busy={chat.busy}
              disabled={chat.loading}
              value={draft}
              onChange={setDraft}
              inputRef={inputRef}
              onSubmit={submit}
              placeholder={isPage ? undefined : 'Hỏi về thuế và kế toán…'}
            />
          </div>
        }
      >
        <div className={'flex w-full flex-col' + (isPage ? ' mx-auto max-w-[760px] gap-8' : ' gap-6')}>
          {empty &&
            (isPage ? (
              <div className='flex flex-col gap-5 pt-8'>
                <div>
                  <div className='mb-2 -ml-2'>
                    <AssistantMascot size={96} />
                  </div>
                  <h2
                    className='text-text-strong'
                    style={{ font: 'var(--type-h1)', letterSpacing: 'var(--tracking-display)' }}
                  >
                    Hỏi rõ vấn đề. Hiểu rõ căn cứ.
                  </h2>
                  <p className='text-text-muted mt-1.5 max-w-[560px] text-sm'>
                    Đặt câu hỏi về thuế và kế toán. Trợ lý trả lời kèm trích dẫn văn bản pháp luật; có thể gắn sản phẩm
                    để hỏi về mức thuế của sản phẩm đó.
                  </p>
                </div>
                <StarterPrompts items={PAGE_STARTERS} onPick={(p) => void chat.send(p.question ?? p.title)} />
              </div>
            ) : (
              <div className='flex flex-col gap-2.5'>
                <p className='text-text-secondary text-sm leading-relaxed'>
                  Hỏi về thuế và kế toán của doanh nghiệp. Câu trả lời kèm căn cứ pháp lý.
                </p>
                <StarterPrompts
                  items={PAGE_STARTERS.slice(0, 2)}
                  onPick={(p) => void chat.send(p.question ?? p.title)}
                />
              </div>
            ))}
          {chat.loading && <StateView kind='loading' compact title='Đang tải cuộc trò chuyện…' />}
          {chat.loadError && (
            <Alert
              tone='danger'
              title='Không tải được cuộc trò chuyện'
              actions={
                <Button size='sm' onClick={() => void chat.reload()}>
                  Thử lại
                </Button>
              }
            >
              {chat.loadError}
            </Alert>
          )}
          {chat.items.map(renderItem)}
          {chat.busy &&
            (worthShowing(chat.thinking) ? (
              <AIMessage
                feedback={false}
                thinking={<ThinkingPanel steps={thinkingSteps(chat.thinking)} startedAt={chat.thinking.startedAt} />}
              />
            ) : (
              <TypingIndicator label={stageLabel(chat.stage)} />
            ))}
          <div ref={endRef} />
        </div>
      </AIPanel>
      <CitationPanel source={source} onClose={() => setSource(null)} />
      <MemoryDialog open={memoryOpen} onClose={() => setMemoryOpen(false)} memory={memory} />
      <Dialog
        open={reviewing !== null}
        onClose={() => setReviewing(null)}
        title='Câu trả lời cần xem lại'
        description={say('Anh/chị cho biết sai ở đâu (không bắt buộc). Trợ lý sẽ nhớ góp ý để lần sau trả lời đúng ý.')}
        icon='exclamation-circle'
        footer={
          <div className='flex justify-end gap-2'>
            <Button onClick={() => setReviewing(null)}>Hủy</Button>
            <Button
              variant='primary'
              onClick={() => {
                const id = reviewing
                setReviewing(null)
                if (id) void feedback(id, false, reviewNote)
              }}
            >
              Gửi
            </Button>
          </div>
        }
      >
        <Textarea
          aria-label='Sai ở đâu'
          rows={4}
          maxLength={2000}
          value={reviewNote}
          placeholder='Ví dụ: phải lập hóa đơn điều chỉnh giảm, không phải hóa đơn mới'
          onChange={(e) => setReviewNote(e.target.value)}
        />
      </Dialog>
    </>
  )
}

export default AssistantConversation
