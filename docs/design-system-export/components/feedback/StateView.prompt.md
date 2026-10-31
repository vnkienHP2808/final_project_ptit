One component for every "nothing to show" situation; always explain why and offer the next step.

```jsx
<StateView kind="empty" title="Chưa có sản phẩm nào" description="Thêm sản phẩm đầu tiên hoặc nhập từ file Excel." actions={<Button variant="primary" icon="plus">Thêm sản phẩm</Button>} />
<StateView kind="permission" description="Trang này dành cho Kế toán và Chủ doanh nghiệp. Liên hệ quản trị viên nếu cần quyền." />
<StateView kind="error" code="ERR_TIMEOUT" actions={<Button icon="reload">Thử lại</Button>} />
```
