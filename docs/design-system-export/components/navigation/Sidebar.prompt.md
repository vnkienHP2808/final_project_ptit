Left app navigation (248px, 72px collapsed) on slate-900. Groups: Tổng quan · Bán hàng · Kho & mua hàng · Tài chính · Nhân sự · Hệ thống.

```jsx
<Sidebar logoSrc="assets/smallbiz-mark.png" workspaceName="Siêu thị Minh Anh" role="OWNER" activeKey="products"
  sections={[{ items: [{ key:'home', label:'Trang chủ', icon:'home' }, { key:'assistant', label:'Trợ lý thuế & kế toán', icon:'robot', ai:true }] },
             { title:'Kho & mua hàng', items: [{ key:'products', label:'Sản phẩm', icon:'shopping', roles:['OWNER','WAREHOUSE_STAFF','ACCOUNTANT'] }] }]} />
```
- Labels match the product's menu constants ("Hóa đơn bán hàng", "Đối soát ngân hàng", "Mức thuế VAT"…).
- The AI assistant is a first-class destination near the top, flagged with `ai: true`.
