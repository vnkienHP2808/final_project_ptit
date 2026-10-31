Badge pre-mapped to SmallBiz backend status codes so labels and colours stay consistent everywhere.

```jsx
<StatusBadge kind="invoice" status="COMPLETED" />      {/* Hoàn tất · green */}
<StatusBadge kind="bank" status="AMOUNT_MISMATCH" />    {/* Lệch số tiền · orange */}
<StatusBadge kind="stocktake" status="PENDING_APPROVAL" />
```
- Mapping table: `StatusBadge.map`. Add new domains there, not ad hoc.
