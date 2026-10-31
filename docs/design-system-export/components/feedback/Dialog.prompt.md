Modal for short forms (create/edit) and mandatory confirmations of irreversible actions.

```jsx
<Dialog size="sm" tone="danger" icon="delete" title="Xóa sản phẩm này?" description="Sữa tươi Vinamilk 1L và 3 biến thể sẽ bị xóa. Không thể hoàn tác."
  onClose={close} footer={<><Button onClick={close}>Hủy</Button><Button variant="danger">Xóa sản phẩm</Button></>} />
```
- Title is a question for confirmations; the destructive button repeats the verb ("Xóa sản phẩm", not "OK").
- Long or multi-step editing → SidePanel or a full page.
