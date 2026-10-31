Search + filter row above a table; shows active filters as chips with "Xóa lọc".

```jsx
<FilterBar resultLabel="248 sản phẩm" onReset={reset} chips={[{ key:'cat', label:'Nhóm: Sữa', onRemove: () => setCat() }]}>
  <Input icon="search" placeholder="Tìm theo tên, SKU, mã vạch…" style={{ width: 300 }} />
  <Select placeholder="Tất cả nhóm" options={cats} style={{ width: 180 }} />
</FilterBar>
```
