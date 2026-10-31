56px white bar above page content: breadcrumbs left, global search, notifications, AI toggle and account on the right.

```jsx
<TopBar title={<Breadcrumbs items={[{label:'Kho & mua hàng'},{label:'Sản phẩm'}]} />}
  search={<Input icon="search" placeholder="Tìm sản phẩm, hóa đơn, khách hàng…" size="sm" />}
  actions={<><IconButton icon="bell" label="Thông báo" /><Button variant="ai" size="sm" icon="robot">Trợ lý</Button></>}
  user={{ name: 'Trần Thu Hà', role: 'Kế toán' }} />
```
