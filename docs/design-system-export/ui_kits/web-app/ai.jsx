(() => {
// Scripted assistant conversation used by the AI side panel and the assistant page.
const { AIMessage, CitationRef, ClarificationCard, CalculationCard, LimitationNote, AISuggestion, TypingIndicator, SidePanel, Badge, Button, DescriptionList } = window.SmallBizManagerDesignSystem_43da45;

const nowHM = () => { const d = new Date(); return String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0'); };

function useAIConversation(initial = []) {
  const [messages, setMessages] = React.useState(initial);
  const [busy, setBusy] = React.useState(false);
  const ask = React.useCallback((text, ctx = {}) => {
    const t = nowHM();
    setMessages((m) => [...m, { role: 'user', text, time: t }]);
    setBusy(true);
    setTimeout(() => {
      setMessages((m) => {
        const prevClarify = m.slice().reverse().find((x) => x.role === 'assistant');
        let reply;
        if (prevClarify && prevClarify.kind === 'clarify') reply = { kind: 'cit', revenue: text };
        else if (/tndn|thu nhập doanh nghiệp/i.test(text)) reply = { kind: 'clarify' };
        else if (/vat|gtgt|thuế/i.test(text) && ctx.product) reply = { kind: 'vat', product: ctx.product };
        else if (/vat|gtgt|thuế|hóa đơn|kế toán|khấu trừ/i.test(text)) reply = { kind: 'general' };
        else reply = { kind: 'scope' };
        return [...m, { role: 'assistant', time: nowHM(), ...reply }];
      });
      setBusy(false);
    }, 1200);
  }, []);
  return { messages, busy, ask, reset: () => setMessages([]) };
}

function AssistantTurn({ m, onCite, onAsk, onApplySuggestion, compact }) {
  const C = window.SB_DATA.citations;
  if (m.role === 'user') return <AIMessage role="user" time={m.time}>{m.text}</AIMessage>;
  if (m.kind === 'vat') {
    const p = m.product;
    const ok = p.vat !== 10;
    return (
      <AIMessage status="answered" time={m.time} citations={C.vat} onCitation={onCite}
        extra={<>
          {!ok && <AISuggestion actions={<><Button size="sm" variant="ai" icon="edit" onClick={onApplySuggestion}>Mở form sửa VAT</Button><Button size="sm" variant="ghost">Bỏ qua</Button></>}>
            Đổi mức thuế của <strong>{p.name}</strong> từ 10% sang <strong>8% — Giảm thuế GTGT</strong>. Thay đổi chỉ có hiệu lực sau khi anh/chị lưu trong form sản phẩm.
          </AISuggestion>}
          <LimitationNote items={['Mức giảm áp dụng cho hàng bán từ 01/07/2025 đến hết 31/12/2026.', 'Chưa xét trường hợp hàng khuyến mại, biếu tặng.']} />
        </>}>
        {ok ? (
          <p><strong>Đúng.</strong> {p.name} thuộc nhóm hàng đang chịu thuế suất 10% nhưng được <strong>giảm xuống 8%</strong> trong giai đoạn hiện hành <CitationRef n={1} onClick={() => onCite(C.vat[0])} />. Mức “{p.vatName} {p.vat}%” đang gắn với sản phẩm là phù hợp.</p>
        ) : (
          <><p><strong>Có thể chưa đúng.</strong> {p.name} đang được gắn thuế suất 10% <CitationRef n={2} onClick={() => onCite(C.vat[1])} />. Mặt hàng này không thuộc danh mục bị loại trừ, nên nhiều khả năng được <strong>giảm còn 8%</strong> <CitationRef n={1} onClick={() => onCite(C.vat[0])} />.</p><p>Anh/chị nên kiểm tra lại trước khi xuất hóa đơn tiếp theo.</p></>
        )}
      </AIMessage>
    );
  }
  if (m.kind === 'clarify') {
    return (
      <AIMessage status="needs_clarification" time={m.time} feedback={false}
        extra={<ClarificationCard question="Tổng doanh thu dự kiến cả năm 2026 của doanh nghiệp khoảng bao nhiêu?" options={['Không quá 3 tỷ đồng', 'Từ 3 đến 50 tỷ đồng', 'Trên 50 tỷ đồng']} onSelect={(v) => onAsk(v)} hint="Thuế suất TNDN phụ thuộc vào doanh thu năm. Chọn một mức hoặc nhập số cụ thể." />}>
        <p>Để ước tính thuế TNDN, trợ lý cần biết thêm một thông tin.</p>
      </AIMessage>
    );
  }
  if (m.kind === 'cit') {
    const rate = /trên 50/i.test(m.revenue) ? 20 : /3 đến 50/i.test(m.revenue) ? 17 : 15;
    const revenue = rate === 15 ? 2840000000 : rate === 17 ? 12600000000 : 64000000000;
    const cost = Math.round(revenue * 0.885);
    const income = revenue - cost;
    return (
      <AIMessage status="answered" time={m.time} citations={C.cit} onCitation={onCite}
        extra={<>
          <CalculationCard basis="Ước tính" rows={[
            { label: 'Doanh thu năm 2026', note: '9 tháng thực tế + 3 tháng dự kiến', value: revenue },
            { op: '−', label: 'Chi phí được trừ', note: 'Giá vốn, lương, thuê mặt bằng, điện nước', value: cost },
            { op: '=', label: 'Thu nhập tính thuế', value: income },
            { op: '×', label: 'Thuế suất TNDN', value: rate + '%' }]}
            result={{ label: 'Thuế TNDN tạm tính cả năm', value: Math.round(income * rate / 100) }}
            note="Số liệu lấy từ hóa đơn bán hàng và phiếu nhập đã ghi nhận đến 28/10/2026." />
          <LimitationNote items={['Giả định không có thu nhập miễn thuế và không có lỗ được chuyển.', 'Chi phí được trừ cần đủ hóa đơn, chứng từ hợp lệ.']} />
        </>}>
        <p>Với doanh thu năm {rate === 15 ? 'không quá 3 tỷ đồng' : rate === 17 ? 'từ 3 đến 50 tỷ đồng' : 'trên 50 tỷ đồng'}, doanh nghiệp áp dụng <strong>thuế suất {rate}%</strong> <CitationRef n={1} onClick={() => onCite(C.cit[0])} />. Ước tính dựa trên dữ liệu trong SmallBiz:</p>
      </AIMessage>
    );
  }
  if (m.kind === 'general') {
    return (
      <AIMessage status="insufficient_evidence" time={m.time} extra={<LimitationNote kind="scope" title="Chưa đủ căn cứ để kết luận.">Anh/chị có thể gắn sản phẩm hoặc hóa đơn cụ thể để trợ lý tra cứu chính xác hơn.</LimitationNote>}>
        <p>Trợ lý chưa tìm thấy văn bản đủ rõ cho tình huống này trong kho dữ liệu pháp luật hiện có.</p>
      </AIMessage>
    );
  }
  return (
    <AIMessage status="out_of_scope" time={m.time} feedback={false} extra={<LimitationNote kind="scope" />}>
      <p>Trợ lý chỉ hỗ trợ câu hỏi về thuế và kế toán cho doanh nghiệp của anh/chị. Anh/chị có thể hỏi về thuế GTGT, hóa đơn, chi phí được trừ hoặc ước tính thuế TNDN.</p>
    </AIMessage>
  );
}

function SourcePanel({ source, onClose }) {
  if (!source) return null;
  return (
    <SidePanel overlay eyebrow="Nguồn trích dẫn" title={source.document} onClose={onClose}
      footer={<Button icon="export">Mở văn bản gốc</Button>}>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}><Badge tone="success">{source.validity}</Badge><Badge tone="neutral" dot={false}>{source.location}</Badge></div>
        <DescriptionList items={[{ label: 'Hiệu lực', value: source.effective }, { label: 'Phân loại', value: source.path }]} />
        <div><div style={{ font: 'var(--type-label)', color: 'var(--text-muted)', marginBottom: 8 }}>Đoạn được trích dẫn</div><blockquote className="sb-source__quote">{source.quote}</blockquote></div>
        <p style={{ fontSize: 12, color: 'var(--text-muted)', lineHeight: 1.6 }}>Trích từ kho văn bản pháp luật của SmallBiz. Đối chiếu với văn bản gốc trước khi áp dụng.</p>
      </div>
    </SidePanel>
  );
}

Object.assign(window, { useAIConversation, AssistantTurn, SourcePanel, AITyping: TypingIndicator });

})();
