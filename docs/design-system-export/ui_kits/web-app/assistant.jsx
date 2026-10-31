(() => {
const { AIPanel, ContextChip, Composer, StarterPrompts, Button, Input, Icon } = window.SmallBizManagerDesignSystem_43da45;

function AssistantScreen({ product, onCite }) {
  const conv = useAIConversation();
  const [active, setActive] = React.useState(null);
  const log = React.useRef(null);
  React.useEffect(() => { if (log.current) log.current.scrollTop = log.current.scrollHeight; });
  const starters = [
    { title: 'Ước tính thuế TNDN năm 2026', hint: 'Dựa trên doanh thu và chi phí đã ghi nhận', icon: 'calculator', question: 'Ước tính thuế TNDN năm 2026 cho doanh nghiệp' },
    { title: 'Kiểm tra mức thuế VAT', hint: 'Đối chiếu VAT đang gắn với một sản phẩm', icon: 'percentage', question: 'Nước mắm Nam Ngư đang để VAT 10% có đúng không?' },
    { title: 'Hóa đơn trả hàng', hint: 'Khi nào phải lập hóa đơn điều chỉnh', icon: 'file-text', question: 'Khách trả hàng thì hóa đơn xử lý thế nào?' },
    { title: 'Chi phí được trừ', hint: 'Điều kiện chứng từ để tính vào chi phí', icon: 'account-book', question: 'Chi phí điện nước thuê nhà có được khấu trừ không?' }
  ];
  const ask = (q) => { setActive('new'); conv.ask(q, q.includes('Nam Ngư') ? { product: window.SB_DATA.products[1] } : {}); };
  return (
    <div style={{ display: 'flex', height: '100%', minHeight: 0 }}>
      <aside style={{ width: 280, flexShrink: 0, borderRight: '1px solid var(--border-default)', background: 'var(--surface-card)', display: 'flex', flexDirection: 'column' }}>
        <div style={{ padding: 14, display: 'flex', flexDirection: 'column', gap: 10, borderBottom: '1px solid var(--border-subtle)' }}>
          <Button variant="primary" icon="plus" block onClick={() => { conv.reset(); setActive(null); }}>Cuộc trò chuyện mới</Button>
          <Input size="sm" icon="search" placeholder="Tìm trong lịch sử…" />
        </div>
        <div style={{ padding: '12px 10px', display: 'flex', flexDirection: 'column', gap: 2, overflow: 'auto' }}>
          <div className="sb-sidebar__group" style={{ color: 'var(--text-muted)', padding: '4px 8px 8px' }}>Lịch sử</div>
          {window.SB_DATA.sessions.map((s) => (
            <button key={s.id} type="button" onClick={() => setActive(s.id)} style={{ textAlign: 'left', border: 0, borderRadius: 8, padding: '9px 10px', cursor: 'pointer', background: active === s.id ? 'var(--ai-surface-strong)' : 'transparent', display: 'flex', flexDirection: 'column', gap: 3 }}>
              <span style={{ font: '500 13px/1.35 var(--font-sans)', color: 'var(--text-strong)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{s.title}</span>
              <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>{s.ctx} · {s.when}</span>
            </button>
          ))}
        </div>
      </aside>
      <div style={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column' }}>
        <AIPanel variant="page"
          context={<div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', maxWidth: 820, margin: '0 auto', width: '100%' }}>
            <ContextChip compact kind="business" title="Siêu thị Minh Anh · Khấu trừ · Kê khai theo quý" onRemove={undefined} />
            <ContextChip compact kind="period" title="Áp dụng ngày 28/10/2026" />
            {product && <ContextChip compact kind="product" title={product.name} />}
          </div>}
          composer={<div style={{ maxWidth: 820, margin: '0 auto' }}><Composer busy={conv.busy} onSubmit={ask} /></div>}>
          <div ref={log} style={{ maxWidth: 820, width: '100%', margin: '0 auto', display: 'flex', flexDirection: 'column', gap: 20 }}>
            {conv.messages.length === 0 && !conv.busy && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 20, paddingTop: 32 }}>
                <div>
                  <span className="sb-aipanel__mark" style={{ width: 40, height: 40, fontSize: 20, marginBottom: 14 }}><Icon name="robot" /></span>
                  <h2 style={{ font: 'var(--type-h1)', letterSpacing: 'var(--tracking-display)', color: 'var(--text-strong)' }}>Hỏi rõ vấn đề. Hiểu rõ căn cứ.</h2>
                  <p style={{ fontSize: 14, color: 'var(--text-muted)', marginTop: 6, maxWidth: 560 }}>Đặt câu hỏi về thuế và kế toán. Trợ lý dùng hồ sơ doanh nghiệp và dữ liệu bán hàng của anh/chị, kèm trích dẫn văn bản pháp luật.</p>
                </div>
                <StarterPrompts items={starters} onPick={(s) => ask(s.question)} />
              </div>
            )}
            {conv.messages.map((m, i) => <AssistantTurn key={i} m={m} onCite={onCite} onAsk={(v) => conv.ask(v)} />)}
            {conv.busy && <AITyping />}
          </div>
        </AIPanel>
      </div>
    </div>
  );
}

function ContextualAIPanel({ product, onClose, onExpand, onCite, onApplySuggestion }) {
  const conv = useAIConversation();
  const [ctx, setCtx] = React.useState(product);
  React.useEffect(() => setCtx(product), [product]);
  const ref = React.useRef(null);
  React.useEffect(() => { const el = ref.current && ref.current.closest('.sb-aipanel__log'); if (el) el.scrollTop = el.scrollHeight; });
  const prompts = ctx ? ['Mức thuế VAT hiện tại có đúng không?', 'Sản phẩm này xuất hóa đơn thế nào?'] : ['Ước tính thuế TNDN năm 2026', 'Kỳ kê khai GTGT tiếp theo là khi nào?'];
  return (
    <AIPanel onClose={onClose} onExpand={onExpand}
      context={ctx ? <ContextChip kind="product" title={ctx.name} meta={ctx.sku + ' · VAT ' + ctx.vat + '% · ' + ctx.cat} onRemove={() => setCtx(null)} /> : <ContextChip kind="business" title="Siêu thị Minh Anh" meta="Bán lẻ tổng hợp · Khấu trừ · Kê khai theo quý" />}
      composer={<Composer busy={conv.busy} placeholder={ctx ? 'Hỏi về thuế của sản phẩm này…' : undefined} onSubmit={(q) => conv.ask(q, { product: ctx })} />}>
      <div ref={ref} style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
        {conv.messages.length === 0 && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            <p style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.6 }}>{ctx ? 'Trợ lý đang xem thông tin của sản phẩm này. Câu trả lời kèm căn cứ pháp lý.' : 'Hỏi về thuế và kế toán của doanh nghiệp.'}</p>
            {prompts.map((p) => <button key={p} type="button" className="sb-starter" onClick={() => conv.ask(p, { product: ctx })}><span className="sb-starter__icon"><Icon name="message" size={13} /></span><strong style={{ fontWeight: 500 }}>{p}</strong></button>)}
          </div>
        )}
        {conv.messages.map((m, i) => <AssistantTurn key={i} m={m} onCite={onCite} onAsk={(v) => conv.ask(v, { product: ctx })} onApplySuggestion={onApplySuggestion} />)}
        {conv.busy && <AITyping />}
      </div>
    </AIPanel>
  );
}

Object.assign(window, { AssistantScreen, ContextualAIPanel });

})();
