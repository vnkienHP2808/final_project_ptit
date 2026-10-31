Shell for the AI tax & accounting assistant: header, pinned context, message log, composer, disclaimer.

```jsx
<AIPanel onClose={close} onExpand={openPage}
  context={<ContextChip kind="product" title="Sữa tươi Vinamilk 1L" meta="SKU VNM-ST-1L · VAT 8% · Sữa & chế phẩm" onRemove={detach} />}
  composer={<Composer placeholder="Hỏi về thuế của sản phẩm này…" />}>
  <AIMessage role="user">Sản phẩm này đang chịu thuế GTGT bao nhiêu?</AIMessage>
  <AIMessage role="assistant" status="answered" citations={[…]}>…</AIMessage>
</AIPanel>
```
- Sits beside the page (push, not overlay) so the record stays readable.
- Always show context: what product/business/date the answer is about.
