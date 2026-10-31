White bordered container (12px radius, xs shadow) holding one coherent block of saved business data.

```jsx
<Card title="Thông tin chung" icon="file-text" actions={<Button size="sm" icon="edit">Sửa</Button>}>…</Card>
<Card flush title="Danh sách sản phẩm"><DataTable … /></Card>
```
- Cards hold saved records. AI output never goes in a plain Card — use AISuggestion.
