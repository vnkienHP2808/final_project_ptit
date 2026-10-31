Renders dates in the product's single Vietnamese format; use for every date/time in tables, details and AI context.

```jsx
<DateText value="2026-10-28T09:15:00" />              {/* 28/10/2026 */}
<DateText value={inv.createdAt} mode="datetime" />    {/* 28/10/2026 09:15 */}
<DateText value={period} mode="month" />              {/* Tháng 10/2026 */}
```
- 24-hour clock, no seconds. Relative mode only in activity feeds and chat history.
