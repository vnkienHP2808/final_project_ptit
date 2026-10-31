Transient top-right notification confirming a completed action or a background event (payment received).

```jsx
<ToastStack>
  <Toast tone="success" title="Đã lưu sản phẩm" description="Sữa tươi Vinamilk 1L" />
  <Toast tone="info" title="Tiền đã về: +245.000 đ" description="Hóa đơn HD-0012 đã được thanh toán qua QR." />
</ToastStack>
```
- Auto-dismiss success after ~4s; errors stay until closed. Copy is past tense: "Đã lưu…", "Đã xóa…".
