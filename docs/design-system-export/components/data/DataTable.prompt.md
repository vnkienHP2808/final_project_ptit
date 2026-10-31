The workhorse list view for products, invoices, suppliers, transactions, employees. Place inside `<Card flush>` with a FilterBar above and Pagination below.

```jsx
<DataTable rowKey="id" rows={products} onRowClick={open}
  columns={[
    { key: 'name', title: 'Sản phẩm', render: p => <div className="sb-table__primary">{p.name}</div> },
    { key: 'vat', title: 'VAT', render: p => <Tag>{p.vat}%</Tag>, width: 90 },
    { key: 'price', title: 'Giá bán', align: 'num', render: p => <Money value={p.price} /> },
  ]}
  empty={<StateView kind="empty" compact title="Chưa có sản phẩm nào" />} />
```
- Money and quantity columns: `align: 'num'`. Dates: `<DateText>`. Status: `<StatusBadge>`.
- Primary cell text `.sb-table__primary`, secondary line `.sb-table__secondary` (SKU, unit).
