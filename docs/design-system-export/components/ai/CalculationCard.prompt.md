Step-by-step figure (e.g. corporate income tax estimate) shown inside an assistant answer.

```jsx
<CalculationCard basis="Ước tính" rows={[
  { label:'Doanh thu tính thuế', note:'Quý 3/2026', value: 1840000000 },
  { op:'−', label:'Chi phí được trừ', value: 1512000000 },
  { op:'=', label:'Thu nhập tính thuế', value: 328000000 },
  { op:'×', label:'Thuế suất TNDN', value:'15%' }]}
  result={{ label:'Thuế TNDN tạm tính', value: 49200000 }}
  note="Giả định không có thu nhập miễn thuế và lỗ được chuyển." />
```
- Always label the basis. Never present an estimate as a filed amount.
