One turn in the assistant conversation. User turns are dark slate bubbles on the right; assistant turns are white cards with answer → structured blocks → citations → status/feedback.

```jsx
<AIMessage role="user" time="09:42">Sữa tươi có được giảm thuế GTGT không?</AIMessage>
<AIMessage status="answered" time="09:42" citations={cites} onCitation={openSource}
  extra={<LimitationNote items={['Áp dụng đến 31/12/2026.']} />}>
  <p>Có. Sữa tươi thuộc nhóm hàng được <strong>giảm thuế GTGT từ 10% xuống 8%</strong> <CitationRef n={1} />.</p>
</AIMessage>
```
- Order inside an answer: direct answer first, then calculation, then limitations, then sources.
