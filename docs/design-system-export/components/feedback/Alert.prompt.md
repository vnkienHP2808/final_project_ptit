Inline, persistent message inside a page or dialog (e.g. "6 giao dịch chưa khớp hóa đơn").

```jsx
<Alert tone="warning" title="Có 6 giao dịch chờ đối soát" actions={<Button size="sm">Xem giao dịch</Button>}>
  Tiền đã về tài khoản nhưng chưa gắn với hóa đơn nào.
</Alert>
```
- For transient confirmations ("Đã lưu sản phẩm") use Toast instead.
