Question input for the assistant (Enter sends, Shift+Enter new line), plus TypingIndicator and StarterPrompts for empty conversations.

```jsx
<Composer onSubmit={ask} busy={waiting} />
<TypingIndicator />
<StarterPrompts onPick={p => ask(p.question)} items={[{ title:'Thuế GTGT của sản phẩm', hint:'Kiểm tra mức thuế đang gắn có đúng không', icon:'percentage' }]} />
```
