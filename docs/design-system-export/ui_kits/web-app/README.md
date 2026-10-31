# SmallBiz web app — UI kit

Click-through recreation of the SmallBiz Manager desktop web app, composed from the design-system components (`window.SmallBizManagerDesignSystem_43da45`).

Source of truth: `Đồ_án/final_project_ptit/frontend` (React 18 + Ant Design 5 + Tailwind 4) for layout, menu, roles, status labels and formats; `Đồ_án/final_project_ptit/AI_service/test_ui` for the assistant conversation (message structure, clarification, citations, status labels, composer copy). The kit restyles those screens onto this system's tokens; structure and copy follow the code.

## Files
- `index.html` — entry; loads React, the compiled bundle, then the screen scripts.
- `data.js` — sample company, products, invoices, bank transactions, chat sessions, citations (illustrative values).
- `shell.jsx` — `App`: sidebar (role-filtered, from `menu.constant.ts`), top bar, role switcher, routing, toasts, AI panel slot.
- `screens.jsx` — Login, Trang chủ, Sản phẩm (list), Chi tiết sản phẩm, Đối soát ngân hàng.
- `assistant.jsx` — dedicated Trợ lý page (history + conversation) and the contextual right-side AI panel.
- `ai.jsx` — scripted conversation: VAT check with product context, clarification → CIT estimate, insufficient evidence, out of scope; citation source panel.

## Try it
1. Trang chủ → click "Tiền chờ đối soát" or the alert.
2. Sản phẩm → filter, click a row → "Hỏi trợ lý về sản phẩm này" → pick a prompt. "Nước mắm Nam Ngư" (VAT 10%) produces an unsaved AI suggestion.
3. Click a citation to open the source side panel.
4. Trợ lý thuế & kế toán → "Ước tính thuế TNDN năm 2026" → answer the clarification → calculation card.
5. Account menu (top right) → switch role to "Nhân viên bán hàng" and open Đối soát → permission state.

Screens not listed above render a labelled placeholder; they exist in the product but were not recreated.
