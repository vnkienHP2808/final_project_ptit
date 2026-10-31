Formats VND consistently (dot thousands separator, " đ" suffix, true minus sign, tabular figures). Use for every amount.

```jsx
<Money value={1250000} />                 {/* 1.250.000 đ */}
<Money value={-320000} tone="auto" />     {/* −320.000 đ in red */}
<Money value={2450000000} compact />      {/* 2,45 tỷ đ */}
Money.format(98000)                       // "98.000 đ"
```
- Right-align money columns (DataTable `align: 'num'`).
- No decimals for VND. Never write "VNĐ" or "₫" in UI copy.
