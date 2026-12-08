import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import {
  AIMessage,
  AIPanel,
  AISuggestion,
  AnswerDetails,
  Button,
  CalculationCard,
  CitationList,
  CitationRef,
  ClarificationCard,
  Composer,
  ContextChip,
  LimitationNote,
  StarterPrompts,
  TypingIndicator
} from '@/shared/design-system'

const cites = [{ n: 1, document: 'Nghị định 174/2025/NĐ-CP', location: 'Điều 1, khoản 1', validity: 'Còn hiệu lực' }]

it('AIMessage renders a user bubble on the right with the default author', () => {
  const { container } = render(
    <AIMessage role='user' time='09:42'>
      Sữa tươi có được giảm thuế GTGT không?
    </AIMessage>
  )
  expect(container.querySelector('.sb-msg--user .sb-msg__bubble')).toHaveTextContent('Sữa tươi có được giảm')
  expect(screen.getByText('Anh/chị')).toBeInTheDocument()
  expect(screen.getByText('09:42')).toBeInTheDocument()
})

it('AIMessage renders answer, extra blocks, citations, status badge and feedback for the assistant', async () => {
  const onCitation = vi.fn()
  const onFeedback = vi.fn()
  const { container } = render(
    <AIMessage
      status='answered'
      time='09:42'
      citations={cites}
      onCitation={onCitation}
      onFeedback={onFeedback}
      extra={<LimitationNote items={['Áp dụng đến 31/12/2026.']} />}
    >
      <p>
        Có. Sữa tươi thuộc nhóm hàng được <strong>giảm thuế GTGT từ 10% xuống 8%</strong> <CitationRef n={1} />.
      </p>
    </AIMessage>
  )
  expect(screen.getByText('Trợ lý AI')).toBeInTheDocument()
  expect(container.querySelector('.sb-msg--assistant .sb-msg__answer')).toHaveTextContent('Có. Sữa tươi')
  expect(screen.getByText('Áp dụng đến 31/12/2026.')).toBeInTheDocument()
  expect(screen.getByText('Đã trả lời')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: /Nghị định 174\/2025/ }))
  expect(onCitation).toHaveBeenCalledWith(cites[0])
  await userEvent.click(screen.getByRole('button', { name: 'Đúng / Hữu ích' }))
  await userEvent.click(screen.getByRole('button', { name: 'Cần xem lại' }))
  expect(onFeedback.mock.calls).toEqual([[true], [false]])
})

it('AIMessage hides feedback when feedback=false and marks the chosen feedback', () => {
  const { rerender } = render(
    <AIMessage status='needs_clarification' feedback={false}>
      x
    </AIMessage>
  )
  expect(screen.queryByRole('button', { name: 'Cần xem lại' })).toBeNull()
  expect(screen.getByText('Cần bổ sung')).toBeInTheDocument()
  rerender(<AIMessage feedbackValue={false}>x</AIMessage>)
  expect(screen.getByRole('button', { name: 'Cần xem lại' })).toHaveAttribute('aria-pressed', 'true')
  expect(screen.getByRole('button', { name: 'Đúng / Hữu ích' })).toHaveAttribute('aria-pressed', 'false')
})

it('AIMessage copy button calls onCopy', async () => {
  const onCopy = vi.fn()
  render(<AIMessage onCopy={onCopy}>x</AIMessage>)
  await userEvent.click(screen.getByRole('button', { name: 'Sao chép' }))
  expect(onCopy).toHaveBeenCalledTimes(1)
})

it('AIPanel renders header, context, log, composer and disclaimer; close and expand work', async () => {
  const onClose = vi.fn()
  const onExpand = vi.fn()
  const { container } = render(
    <AIPanel
      onClose={onClose}
      onExpand={onExpand}
      context={<ContextChip kind='product' title='Sữa tươi Vinamilk 1L' meta='SKU VNM-ST-1L · VAT 8%' />}
      composer={<Composer placeholder='Hỏi về thuế của sản phẩm này…' />}
    >
      <AIMessage role='user'>Sản phẩm này đang chịu thuế GTGT bao nhiêu?</AIMessage>
    </AIPanel>
  )
  expect(screen.getByRole('region', { name: 'Trợ lý thuế & kế toán' })).toHaveClass('sb-aipanel')
  expect(screen.getByText('Trả lời kèm căn cứ pháp lý')).toBeInTheDocument()
  expect(screen.getByRole('log')).toHaveTextContent('Sản phẩm này đang chịu thuế GTGT')
  expect(screen.getByText('Trợ lý có thể sai. Kiểm tra nguồn trích dẫn trước khi áp dụng.')).toBeInTheDocument()
  expect(container.querySelector('.sb-aipanel__context')).toHaveTextContent('Sữa tươi Vinamilk 1L')
  await userEvent.click(screen.getByRole('button', { name: 'Mở trang Trợ lý' }))
  await userEvent.click(screen.getByRole('button', { name: 'Đóng' }))
  expect(onExpand).toHaveBeenCalledTimes(1)
  expect(onClose).toHaveBeenCalledTimes(1)
})

it('AIPanel page variant has no header', () => {
  const { container } = render(<AIPanel variant='page'>x</AIPanel>)
  expect(container.querySelector('.sb-aipanel--page')).not.toBeNull()
  expect(container.querySelector('.sb-aipanel__head')).toBeNull()
})

it('AISuggestion shows the unsaved marker and actions', () => {
  render(
    <AISuggestion
      actions={
        <Button size='sm' variant='ai'>
          Mở form sửa VAT
        </Button>
      }
    >
      Sản phẩm này có thể thuộc nhóm <strong>giảm thuế còn 8%</strong>.
    </AISuggestion>
  )
  expect(screen.getByText('Gợi ý từ trợ lý')).toBeInTheDocument()
  expect(screen.getByText('Chưa lưu vào hệ thống')).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Mở form sửa VAT' })).toBeInTheDocument()
})

it('AISuggestion hides the unsaved marker when unsavedLabel is null', () => {
  render(<AISuggestion unsavedLabel={null}>x</AISuggestion>)
  expect(screen.queryByText('Chưa lưu vào hệ thống')).toBeNull()
})

it('CalculationCard formats numbers as money and shows basis, result and note', () => {
  const { container } = render(
    <CalculationCard
      basis='Ước tính'
      rows={[
        { label: 'Doanh thu tính thuế', note: 'Quý 3/2026', value: 1840000000 },
        { op: '−', label: 'Chi phí được trừ', value: 1512000000 },
        { op: '×', label: 'Thuế suất TNDN', value: '15%' }
      ]}
      result={{ label: 'Thuế TNDN tạm tính', value: 49200000 }}
      note='Giả định không có thu nhập miễn thuế và lỗ được chuyển.'
    />
  )
  expect(screen.getByText('Cách tính')).toBeInTheDocument()
  expect(screen.getByText('Ước tính')).toBeInTheDocument()
  expect(container.querySelectorAll('.sb-calc__row')).toHaveLength(3)
  // Số dùng Money (số và đơn vị nằm ở hai phần tử con), chữ giữ nguyên
  const values = [...container.querySelectorAll('.sb-calc__val')].map((el) => el.textContent?.replace(/\s/g, ''))
  expect(values).toEqual(['1.840.000.000đ', '1.512.000.000đ', '15%'])
  expect(container.querySelector('.sb-calc__val .sb-money')).not.toBeNull()
  expect(container.querySelector('.sb-calc__result strong')?.textContent?.replace(/\s/g, '')).toBe('49.200.000đ')
  expect(screen.getByText('Giả định không có thu nhập miễn thuế và lỗ được chuyển.')).toBeInTheDocument()
})

it('CitationList lists sources with count and returns null when empty', async () => {
  const onOpen = vi.fn()
  const { container, rerender } = render(<CitationList citations={cites} onOpen={onOpen} />)
  expect(screen.getByText(/Căn cứ pháp lý/)).toHaveTextContent('Căn cứ pháp lý (1)')
  expect(screen.getByText('Điều 1, khoản 1')).toBeInTheDocument()
  expect(screen.getByText('Còn hiệu lực')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: /Nghị định/ }))
  expect(onOpen).toHaveBeenCalledWith(cites[0])
  rerender(<CitationList citations={[]} />)
  expect(container.querySelector('.sb-cites')).toBeNull()
})

it('CitationRef is a numbered inline button', async () => {
  const onClick = vi.fn()
  render(<CitationRef n={2} onClick={onClick} />)
  const btn = screen.getByRole('button', { name: 'Nguồn 2' })
  expect(btn).toHaveTextContent('2')
  expect(btn).toHaveClass('sb-cite-inline')
  await userEvent.click(btn)
  expect(onClick).toHaveBeenCalledTimes(1)
})

it('ClarificationCard renders the question and string or object options', async () => {
  const onSelect = vi.fn()
  const { rerender } = render(
    <ClarificationCard
      question='Doanh nghiệp của anh/chị nộp thuế GTGT theo phương pháp nào?'
      options={['Khấu trừ', 'Trực tiếp trên doanh thu', 'Chưa rõ']}
      onSelect={onSelect}
    />
  )
  expect(screen.getByRole('group', { name: 'Trợ lý cần bổ sung thông tin' })).toBeInTheDocument()
  expect(screen.getByText('Doanh nghiệp của anh/chị nộp thuế GTGT theo phương pháp nào?')).toBeInTheDocument()
  expect(screen.getByText('Chọn một phương án hoặc trả lời trong ô bên dưới.')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Khấu trừ' }))
  expect(onSelect).toHaveBeenCalledWith('Khấu trừ')
  rerender(<ClarificationCard question='Q' options={[{ value: 'a', label: 'Lựa chọn A' }]} value='a' />)
  expect(screen.getByRole('button', { name: 'Lựa chọn A' })).toHaveAttribute('aria-pressed', 'true')
  // Hộp chọn sản phẩm có tiêu đề riêng, không lẫn với câu hỏi bổ sung dữ kiện
  rerender(<ClarificationCard title='Chọn sản phẩm' question='Sản phẩm nào?' />)
  expect(screen.getByRole('group', { name: 'Chọn sản phẩm' })).toBeInTheDocument()
  expect(screen.queryByText('Trợ lý cần bổ sung thông tin')).toBeNull()
})

it('ClarificationCard disables options when disabled', async () => {
  const onSelect = vi.fn()
  render(<ClarificationCard question='Q' options={['A']} onSelect={onSelect} disabled />)
  expect(screen.getByRole('button', { name: 'A' })).toBeDisabled()
})

it('Composer sends on Enter, keeps Shift+Enter as newline and clears its own value', async () => {
  const onSubmit = vi.fn()
  render(<Composer onSubmit={onSubmit} />)
  const box = screen.getByRole('textbox', { name: 'Câu hỏi' })
  expect(screen.getByRole('button', { name: 'Gửi câu hỏi' })).toBeDisabled()
  await userEvent.type(box, 'Dòng 1{Shift>}{Enter}{/Shift}Dòng 2')
  expect(box).toHaveValue('Dòng 1\nDòng 2')
  expect(onSubmit).not.toHaveBeenCalled()
  await userEvent.type(box, '{Enter}')
  expect(onSubmit).toHaveBeenCalledWith('Dòng 1\nDòng 2')
  expect(box).toHaveValue('')
  expect(screen.getByText('Enter để gửi · Shift + Enter xuống dòng')).toBeInTheDocument()
})

it('Composer does not send while busy and shows a spinner', async () => {
  const onSubmit = vi.fn()
  const { container } = render(<Composer value='Câu hỏi' onSubmit={onSubmit} busy />)
  expect(screen.getByRole('button', { name: 'Gửi câu hỏi' })).toBeDisabled()
  await userEvent.type(screen.getByRole('textbox', { name: 'Câu hỏi' }), '{Enter}')
  expect(onSubmit).not.toHaveBeenCalled()
  expect(container.querySelector('.sb-spinner')).not.toBeNull()
})

it('TypingIndicator and StarterPrompts render', async () => {
  const onPick = vi.fn()
  const item = {
    title: 'Thuế GTGT của sản phẩm',
    hint: 'Kiểm tra mức thuế đang gắn có đúng không',
    icon: 'percentage' as const
  }
  render(
    <>
      <TypingIndicator />
      <StarterPrompts items={[item]} onPick={onPick} />
    </>
  )
  expect(screen.getByRole('status')).toHaveTextContent('Đang tra cứu văn bản…')
  await userEvent.click(screen.getByRole('button', { name: /Thuế GTGT của sản phẩm/ }))
  expect(onPick).toHaveBeenCalledWith(item)
})

it('ContextChip shows the default eyebrow, meta and change/remove buttons', async () => {
  const onRemove = vi.fn()
  const onChange = vi.fn()
  render(
    <ContextChip
      kind='business'
      title='Hộ kinh doanh · Bán lẻ tạp hóa'
      meta='Kê khai theo quý'
      onChange={onChange}
      onRemove={onRemove}
    />
  )
  expect(screen.getByText('Hồ sơ doanh nghiệp')).toBeInTheDocument()
  expect(screen.getByText('Kê khai theo quý')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Đổi' }))
  await userEvent.click(screen.getByRole('button', { name: 'Bỏ ngữ cảnh' }))
  expect(onChange).toHaveBeenCalledTimes(1)
  expect(onRemove).toHaveBeenCalledTimes(1)
})

it('ContextChip compact shows only the title', () => {
  const { container } = render(<ContextChip compact kind='period' title='Áp dụng ngày 28/10/2026' />)
  expect(container.querySelector('.sb-ctx--compact')).toHaveTextContent('Áp dụng ngày 28/10/2026')
  expect(screen.queryByText('Kỳ áp dụng')).toBeNull()
})

it('LimitationNote renders default titles per kind and items', () => {
  const { container, rerender } = render(
    <LimitationNote items={['Áp dụng cho hàng bán từ 01/07/2025 đến 31/12/2026.', 'Chưa xét hàng khuyến mại.']} />
  )
  expect(screen.getByText('Lưu ý kèm câu trả lời')).toBeInTheDocument()
  expect(container.querySelectorAll('li')).toHaveLength(2)
  rerender(<LimitationNote kind='expert' />)
  expect(screen.getByText('Cần chuyên gia kiểm tra trước khi sử dụng kết luận.')).toBeInTheDocument()
  expect(container.querySelector('.sb-limit--expert')).not.toBeNull()
  rerender(
    <LimitationNote kind='scope' title='Chưa đủ căn cứ để kết luận.'>
      Gắn sản phẩm cụ thể.
    </LimitationNote>
  )
  expect(screen.getByText('Chưa đủ căn cứ để kết luận.')).toBeInTheDocument()
  expect(screen.getByText('Gắn sản phẩm cụ thể.')).toBeInTheDocument()
})

it('a clarification with "- " lines shows the lead line bold and the items as a plain list (feedback 16/11)', () => {
  render(<ClarificationCard question={'Để tính chính xác hơn, anh/chị có thể bổ sung:\n- Mục một;\n- Mục hai.'} />)
  const items = screen.getAllByRole('listitem')
  // Dấu ";" và "." cuối mục bỏ đi (spec 2026-11-16-ai-answer-compact §4.2)
  expect(items.map((li) => li.textContent)).toEqual(['Mục một', 'Mục hai'])
  expect(screen.getByText('Để tính chính xác hơn, anh/chị có thể bổ sung:').tagName).toBe('SPAN')
})

const PERIOD_CLARIFICATION =
  'Để tính chính xác hơn, anh/chị có thể bổ sung:\n' +
  '- Loại hình doanh nghiệp và ngành nghề (chọn "Đổi" trên thanh ngữ cảnh để lưu cho các câu sau);\n' +
  '- Thuế GTGT: thuế GTGT đầu vào của hóa đơn mua dịch vụ (điện, nước…) trong kỳ;\n' +
  '- Thuế TNCN: số thuế TNCN đã khấu trừ ngoài bảng lương trong kỳ (nếu có);\n' +
  '- Thuế TNDN: số BHXH, BHYT, BHTN doanh nghiệp đóng quý 3/2026;\n' +
  '- Thuế TNDN: tổng chi phí được trừ thực tế quý 3/2026.'

const detailCites = [
  { id: 'a', n: 1, document: '114/VBHN-VPQH', location: 'Điều 11 › Khoản 1–3' },
  { id: 'b', n: 3, document: '113/VBHN-VPQH', location: 'Điều 10' },
  { id: 'c', n: 2, document: '113/VBHN-VPQH', location: 'Điều 7' }
]

it('AnswerDetails starts closed and opens caveats grouped by tax (spec 2026-11-16 §4.3)', async () => {
  render(
    <AnswerDetails
      caveats={['Thuế GTGT: 15 phiếu nhập được khấu trừ.', 'Thuế TNDN: số tạm tính.']}
      citations={detailCites}
    />
  )
  expect(screen.queryByText('15 phiếu nhập được khấu trừ.')).toBeNull()
  const toggle = screen.getByRole('button', { name: /2 lưu ý/ })
  expect(toggle).toHaveAttribute('aria-expanded', 'false')
  await userEvent.click(toggle)
  expect(toggle).toHaveAttribute('aria-expanded', 'true')
  expect(screen.getByText('Thuế GTGT')).toBeInTheDocument()
  expect(screen.getByText('15 phiếu nhập được khấu trừ.')).toBeInTheDocument()
  expect(screen.getByText('Số tạm tính.')).toBeInTheDocument()
})

it('AnswerDetails merges sources of one document and opens one section at a time', async () => {
  const onCitation = vi.fn()
  render(<AnswerDetails caveats={['Chưa xét hàng khuyến mại.']} citations={detailCites} onCitation={onCitation} />)
  await userEvent.click(screen.getByRole('button', { name: /1 lưu ý/ }))
  expect(screen.getByText('Chưa xét hàng khuyến mại.')).toBeInTheDocument()
  const sources = screen.getByRole('button', { name: /Căn cứ: 2 văn bản/ })
  expect(sources).toHaveTextContent('114/VBHN-VPQH')
  await userEvent.click(sources)
  expect(screen.queryByText('Chưa xét hàng khuyến mại.')).toBeNull()
  const row = screen.getByText('113/VBHN-VPQH', { selector: '.sb-details__doc' }).closest('li')!
  expect(
    within(row)
      .getAllByRole('button')
      .map((b) => b.textContent)
  ).toEqual(['2Điều 7', '3Điều 10'])
  await userEvent.click(within(row).getByRole('button', { name: /Điều 10/ }))
  expect(onCitation).toHaveBeenCalledWith(detailCites[1])
})

it('AnswerDetails renders nothing without caveats or sources; compact hides document numbers on the toggle', () => {
  const { container, rerender } = render(<AnswerDetails />)
  expect(container).toBeEmptyDOMElement()
  rerender(<AnswerDetails compact citations={detailCites} />)
  expect(screen.getByRole('button', { name: /Căn cứ: 2 văn bản/ })).not.toHaveTextContent('114/VBHN-VPQH')
})

it('AIMessage renders the details row after the extra blocks', () => {
  const { container } = render(
    <AIMessage details={<AnswerDetails caveats={['Lưu ý A.']} />} extra={<span>extra</span>}>
      x
    </AIMessage>
  )
  expect(container.querySelector('.sb-msg__bubble')?.lastElementChild?.previousElementSibling).toHaveClass('sb-details')
})

it('ClarificationCard groups the items by tax and fills the composer template', async () => {
  const onFill = vi.fn()
  render(<ClarificationCard question={PERIOD_CLARIFICATION} onFill={onFill} />)
  const rows = screen.getAllByRole('listitem')
  expect(rows.map((r) => r.querySelector('.sb-clarify__tax')?.textContent)).toEqual(['Chung', 'GTGT', 'TNCN', 'TNDN'])
  // Hai mục TNDN cùng một hàng, mỗi mục một dòng, không lặp tiền tố "Thuế TNDN:"
  expect([...rows[3].querySelectorAll('.sb-clarify__items > span')].map((s) => s.textContent)).toEqual([
    'Số BHXH, BHYT, BHTN doanh nghiệp đóng quý 3/2026',
    'Tổng chi phí được trừ thực tế quý 3/2026'
  ])
  expect(rows[3]).not.toHaveTextContent('Thuế TNDN')
  expect(screen.getByText('Để tính chính xác hơn, anh/chị có thể bổ sung:')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Điền vào ô chat' }))
  expect(onFill.mock.calls[0][0]).toMatch(
    /^Bổ sung số liệu:\n- Thuế GTGT: thuế GTGT đầu vào của hóa đơn mua dịch vụ trong kỳ: /
  )
})

it('ClarificationCard shows no fill button for a single question or without onFill', () => {
  const { rerender } = render(<ClarificationCard question='Doanh nghiệp nộp theo phương pháp nào?' onFill={vi.fn()} />)
  expect(screen.queryByRole('button', { name: 'Điền vào ô chat' })).toBeNull()
  rerender(<ClarificationCard question={PERIOD_CLARIFICATION} />)
  expect(screen.queryByRole('button', { name: 'Điền vào ô chat' })).toBeNull()
})

it('Composer keeps tool buttons outside the clipped hint, so their keyboard focus ring is not cut off', () => {
  render(<Composer tools={<button type='button'>Đính kèm</button>} hint='Gợi ý dài' />)
  const tool = screen.getByRole('button', { name: 'Đính kèm' })
  // .sb-composer__hint cắt phần tràn (overflow: hidden) để rút gọn chữ gợi ý; viền focus vẽ ngoài nút nên bị cắt
  expect(tool.closest('.sb-composer__hint')).toBeNull()
  expect(tool.closest('.sb-composer__bar')).not.toBeNull()
  expect(screen.getByText('Gợi ý dài').closest('.sb-composer__hint')).not.toBeNull()
})
