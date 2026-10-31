Standard action button; use for every clickable command except icon-only toolbars (use IconButton).

```jsx
<Button variant="primary" icon="plus">Thêm sản phẩm</Button>
<Button icon="reload">Tải lại</Button>
<Button variant="danger" loading>Đang xóa…</Button>
<Button variant="ai" icon="robot">Hỏi trợ lý</Button>
```

- `primary` (blue) — the single main action of a page/dialog. `secondary` (white, bordered) — default.
- `ghost` — toolbar/table actions. `subtle` — light blue, secondary emphasis.
- `danger` — destructive confirm inside a Dialog only; `danger-ghost` for row delete.
- `ai` — cyan outline, opens/uses the assistant. Never use AI styling for record-saving actions.
- `loading` disables the button (prevents double-submit).
