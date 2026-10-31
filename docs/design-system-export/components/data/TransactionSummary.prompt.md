Subtotal → discounts → VAT → total block for invoices, purchase orders, POS checkout and payroll slips.

```jsx
<TransactionSummary
  lines={[{ label:'Tạm tính (12 mặt hàng)', value: 1185000 }, { label:'Chiết khấu', value: -35000, tone:'negative' },
          { label:'Thuế GTGT 8%', value: 64815, sub: true }, { label:'Thuế GTGT 10%', value: 21500, sub: true }]}
  total={{ label:'Khách cần trả', value: 1236315 }} />
```
