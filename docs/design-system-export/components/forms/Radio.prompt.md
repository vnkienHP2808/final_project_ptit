One-of-many choice with visible options, e.g. payment method.

```jsx
<Radio name="pay" label="Tiền mặt" checked={m==='CASH'} onChange={() => setM('CASH')} />
<Radio name="pay" label="Chuyển khoản QR" description="Mã QR hết hạn sau 10 phút" checked={m==='TRANSFER'} onChange={() => setM('TRANSFER')} />
```
