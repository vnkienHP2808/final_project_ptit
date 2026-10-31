Read-only key/value fields on detail pages (product, supplier, employee, invoice header).

```jsx
<DescriptionList layout="stacked" items={[{ label:'Nhóm hàng', value:'Sữa & chế phẩm' }, { label:'Mức thuế VAT', value:<Tag tone="info">8%</Tag> }, { label:'Đơn vị', value:'Hộp' }]} />
```
- Empty values render "—", never blank.
