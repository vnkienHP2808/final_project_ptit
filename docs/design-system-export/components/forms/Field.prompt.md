Wraps any form control with label, required mark, hint and inline error.

```jsx
<Field label="Tên sản phẩm" required error={errors.name}>
  <Input value={name} onChange={e => setName(e.target.value)} />
</Field>
```
- Error copy: "Vui lòng nhập …", "… không hợp lệ". Never blame the user.
