# SmallBiz Manager — Design System

**Run your business with clarity. Make decisions with confidence.**
*(Vietnamese: Quản lý rõ ràng. Quyết định vững vàng.)*

SmallBiz Manager is a desktop-first web workspace for Vietnamese small businesses — first supermarkets and grocery retailers with many product categories. One app covers products & variants (SKU, barcode, VAT category), POS sales and invoices (cash + QR bank transfer), purchasing, suppliers and supplier debt, inventory and stocktaking, customers, bank-transaction reconciliation, employees, attendance, leave, payroll and salary rules, role-based navigation and business summaries. A contextual **AI tax & accounting assistant** answers natural-language questions with follow-ups, clarification, legal citations and corporate-income-tax estimates; it is reachable from product details (right-side panel) and from a dedicated page with history.

Users: owners and accountants first; sales, warehouse and HR staff second. Roles in code: `ADMIN, OWNER, ACCOUNTANT, SALES_STAFF, WAREHOUSE_STAFF, HR_STAFF` (labels: Quản trị viên, Chủ doanh nghiệp, Kế toán, Nhân viên bán hàng, Nhân viên kho, Nhân sự).

## Sources
- Codebase (read-only, attached as `Đồ_án/`):
  - `final_project_ptit/frontend` — React 18, Ant Design 5 (`ConfigProvider locale=viVN`, default theme), Tailwind 4, `@ant-design/icons`. Key files: `src/app/layout/{header,sidebar,main}`, `src/shared/constants/menu.constant.ts`, `role.constant.ts`, `src/app/pages/*/…util.ts` (status labels/colours), `shared/utils/number.util.ts` (`formatCurrency` → `1.250.000 đ`).
  - `final_project_ptit-fe/frontend/docs/04-ui-guideline.md` — team UI rules (money right-aligned, `DD/MM/YYYY`, Vietnamese copy, verbs on buttons, confirm destructive actions, desktop ≥1280).
  - `final_project_ptit/AI_service/test_ui` — AI assistant test workspace (`Workspace.tsx`, `features/chat/*`, `styles.css`): Be Vietnam Pro, navy sidebar, message/clarification/citation/status patterns.
  - `Tailieu/` — thesis docs, legal corpus (VAT, CIT, invoices, supermarket rules) used by the assistant.
- Uploads: logo mark, logo lockup and the "3 Minimal Logo Directions" board (Direction 2 "Clarity" recommended) → `assets/`.
- The user noted the product palette need not match the logo exactly.

## Index
- `styles.css` — entry; `@import`s only. → `tokens/` (`fonts, colors, typography, spacing, effects, base`) and each `components/<group>/<group>.css`.
- `guidelines/` — foundation specimen cards (Colors, Type, Spacing, Brand).
- `components/` — React primitives (`.jsx` + `.d.ts` + `.prompt.md`, one card per folder).
- `ui_kits/web-app/` — click-through recreation of the desktop app (see its README).
- `assets/` — `smallbiz-mark.png`, `smallbiz-lockup.png` (transparent), `reference/logo-directions.png`, `images/login-bg.jpg`, `icons/*.svg` (99 Ant Design Outlined glyphs).
- `guidelines/dark-*.html` — dark-mode specimens; `ui_kits/web-app/dark.html` — the kit forced dark (the light kit has a theme toggle in the top bar).
- `thumbnail.html`, `SKILL.md`.

## Components
Namespace at runtime: `window.SmallBizManagerDesignSystem_43da45`.
- **core/** — Icon, Button, IconButton, Badge, StatusBadge, Tag, Money, DateText, Avatar, Tooltip, Spinner, Skeleton
- **forms/** — Field, Input, Select, Textarea, Checkbox, Radio, Switch, SegmentedControl
- **navigation/** — Sidebar, TopBar, Breadcrumbs, PageHeader, Tabs, Pagination
- **data/** — Card, DataTable, FilterBar, StatCard, DescriptionList, TransactionSummary, Thumb
- **feedback/** — Alert, Dialog, SidePanel, Toast, ToastStack, StateView
- **ai/** — AIPanel, AIMessage, ContextChip, CitationList, CitationRef, ClarificationCard, CalculationCard, LimitationNote, AISuggestion, Composer, TypingIndicator, StarterPrompts

### Intentional additions
The codebase has no custom component library (it uses Ant Design directly; `shared/components` holds only check-box, form-field, loading, modal). This set was authored from the brief and mirrors the AntD components the app uses (Table, Tag, Modal, Drawer, Select, notification, Result, Empty) plus:
- **Money / DateText** — the guideline asks for one shared formatter; these make it a component.
- **StatusBadge** — centralises the `*_STATUS_META` maps scattered across page utils.
- **AI family** — formalises patterns from `AI_service/test_ui` (clarification card, citation chips, status label, expert note, caveats, composer) and adds CalculationCard, ContextChip and AISuggestion required by the brief.

## CONTENT FUNDAMENTALS
- **Language:** all UI text is Vietnamese with full diacritics. Never strip accents, never mix English labels into the UI ("Save" → "Lưu").
- **Address:** the product speaks to the user as **anh/chị** in assistant copy and guidance ("Anh/chị hãy nhập câu trả lời…"); system notices are impersonal ("Bạn không có quyền xem trang này" exists in code — prefer impersonal or anh/chị in new copy). The assistant refers to itself as **Trợ lý** / "trợ lý", never "tôi" in UI chrome.
- **Casing:** sentence case everywhere — "Thêm sản phẩm", "Đối soát ngân hàng". Section labels in the sidebar may be uppercase via CSS only.
- **Buttons are verbs:** Lưu, Thêm mới, Cập nhật, Xóa, Hủy, Tải lại, Xóa lọc, Gắn hóa đơn. Destructive confirms repeat the object: "Xóa sản phẩm".
- **Fixed terminology:** Nhà cung cấp, Phiếu nhập hàng, Kiểm kê kho, Hóa đơn bán hàng, Đối soát ngân hàng, Mức thuế VAT / Thuế GTGT, Nghỉ phép, Quy tắc lương.
- **Status words** (from code): Chờ thanh toán · Hoàn tất · Đã hủy · Nháp · Chờ duyệt · Đã duyệt · Bị từ chối · Chờ đối soát · Đã khớp · Lệch số tiền · Cần hoàn tiền · Đã hoàn tiền. AI: Đã trả lời · Cần bổ sung · Chưa đủ nguồn · Ngoài phạm vi · Có lỗi.
- **Empty states** say what is missing and the next step: "Chưa có sản phẩm nào" + "Thêm sản phẩm đầu tiên".
- **Errors** are specific and blame-free: "Vui lòng nhập tên đăng nhập", "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại."
- **Toasts** are past tense: "Đã lưu sản phẩm", "Bạn đã đăng xuất".
- **AI tone:** direct answer first ("Đúng." / "Có thể chưa đúng."), then reasoning, then sources and limits. States assumptions and dates ("Áp dụng đến hết 31/12/2026"). Never presents an estimate as filed: label "Ước tính", "tạm tính". Footer: "Trợ lý có thể sai. Kiểm tra nguồn trích dẫn trước khi áp dụng." Welcome line from code: "Hỏi rõ vấn đề. Hiểu rõ căn cứ."
- **No emoji.** No exclamation marks in system copy. Unicode only for typographic marks (·, —, −, …, ›).
- **Formats:** money `1.250.000 đ` (dot grouping, space + đ, true minus `−`), dates `DD/MM/YYYY`, datetimes `DD/MM/YYYY HH:mm` (24h), periods "Tháng 10/2026", "Quý 3/2026", percentages `8%`. Dashboards may use `18,5 tr đ` / `2,45 tỷ đ`; documents never.

## VISUAL FOUNDATIONS
- **Overall vibe:** orderly, quiet, dependable — a ledger more than a landing page. Density is high but every row has air (52px default table rows).
- **Color:** restrained. Brand **blue** (`--blue-600 #2456E0`) for primary actions, selection, active tab, links. **Slate** for everything else: text (`slate-900/800/600/500`), borders (`slate-200/300`), app canvas `#F4F6FA`, dark navigation `slate-900`. Semantic hues only for status (green done, amber waiting, orange mismatch, red cancelled/refund). **Cyan** (from the logo's cyan facet) is reserved for the AI assistant. Amber also marks AI clarification; blue-tinted chips mark legal citations. Never decorate with colour.
- **Type:** Be Vietnam Pro (designed for Vietnamese; stacked diacritics stay clear) 400/500/600/700. 14px body, 13px dense table text, 12px labels, 24px page titles, 15px/1.75 for AI answer prose. JetBrains Mono for SKUs, barcodes, invoice/transaction ids, document numbers, error codes. Figures use `tabular-nums`; money columns right-aligned.
- **Spacing:** 4px base with 2/6/10 half-steps. Page padding 24, card padding 18, card gaps 16, form gaps 16, control gap 8.
- **Layout:** fixed dark sidebar 248px (72 collapsed) → white 56px top bar → canvas with content max 1440. The AI panel is a 400px right rail that **pushes** content (record stays readable). Side panels (480) overlay for previews. Dialogs 420/560/760. Desktop ≥1280.
- **Backgrounds:** flat. No gradients, textures or illustrations in the app. The only image surface is the login photo (`login-bg.jpg`) under a 55% slate overlay.
- **Cards:** white, 1px `slate-200` border, 12px radius, `shadow-xs`. Header row separated by a hairline; optional subtle footer. Cards hold saved records only.
- **AI vs records:** AI output lives in the assistant panel; when it appears beside records it uses **AISuggestion** — cyan tint, *dashed* border, "Chưa lưu vào hệ thống" marker. Saved data is always solid-bordered white. Applying a suggestion opens the normal form; nothing is written silently.
- **Borders over shadows:** shadows only lift floating layers (menus `md`, dialogs/toasts `lg`, side panel `panel`).
- **Radii:** 4 tags/inline cites · 6 buttons & inputs · 8 nav items, alerts, menus · 12 cards, tables, composer · 16 dialogs · full for status badges and avatars.
- **Hover:** neutral surfaces darken one step (`slate-50/100`); primary darkens to `blue-700`; table rows tint `slate-50`; nav items get 7% white. **Press:** one step darker again (`blue-800`, `slate-200`); no scale/shrink. **Focus:** 3px blue ring at 22% (`--focus-ring`), red ring for danger.
- **Disabled:** slate-100 fill, slate-400 text, no shadow — never just opacity on text.
- **Motion:** short and functional — 120ms colour transitions, 180–280ms panel slide/fade with `cubic-bezier(.16,1,.3,1)`. Messages fade up 6px. Skeleton shimmer for first loads. No bounces, no parallax.
- **Dark mode:** set `data-theme="dark"` on `<html>` (`tokens/theme-dark.css`). Base scales are re-tuned (tints → dark, inks → light) so every semantic alias and component follows automatically; nav, primary hover, AI accent, shadows and focus rings are overridden explicitly. Layering: nav `#070C15` < app `#0B111C` < card `#121A29` < raised `#182133`. Borders carry more weight than shadows. The navy lockup is unreadable on dark — use the mark + white type. Theme is per document, not per subtree. Prefer aliases (`--surface-card`, `--text-*`) over literal `#fff` in new work.
- **Transparency/blur:** only the modal overlay (slate-900 at 45%) and nav hover/active whites. No glassmorphism in the app.
- **Imagery:** product thumbnails are square, 8px radius, neutral placeholder icon when missing (most SKUs). Photography, when used (login), is cool and neutral.
- **Status display:** pill Badge with leading dot for record state; square Tag for attributes (category, VAT rate, unit). Stock quantity colours: red ≤0, amber ≤10, green otherwise (from `getStockTone`).

## ICONOGRAPHY
- **System:** Ant Design Outlined (`@ant-design/icons` in the frontend). 99 glyphs copied from `@ant-design/icons-svg@4.4.2` into `assets/icons/*.svg` and embedded in the `Icon` component (`<Icon name="shopping-cart" />`, `Icon.names` lists all).
- Stroke-like outlined style, 1em by default; 14–16px in controls, 16px in nav, 24px in states. Colour = `currentColor`; muted icons use `slate-400/500`.
- Navigation mapping (from `sidebar/index.tsx`): Khách hàng `contacts`, Nhà cung cấp `shop`, Sản phẩm `shopping`, Hóa đơn `shopping-cart`, Kiểm kê `audit`, Đối soát `bank`, Phiếu nhập `inbox`, Mức thuế VAT `percentage`, Quy tắc lương `calculator`, Nhân viên `team`, Chấm công `calendar`, Nghỉ phép `file-text`, Tài khoản `user`. Assistant: `robot` (cyan). Citations `book`, suggestions `bulb`, expert review `safety`, clarification `question-circle`, calculation `calculator`.
- The AI test UI used a hand-drawn inline icon set; this system standardises on Ant Outlined instead so the assistant matches the rest of the workspace.
- No emoji, no icon fonts, no unicode pictographs as icons.

## Brand assets
- `assets/smallbiz-mark.png` — the "S" hexagon mark (blue / sky / cyan facets), transparent. Use ≥16px; on dark navigation as-is.
- `assets/smallbiz-lockup.png` — mark + "SmallBiz Manager" in navy, for light backgrounds (login, documents).
- No white/monochrome lockup was supplied; on dark surfaces render the mark plus the name in Be Vietnam Pro 600 white (as the Sidebar does).

## Fonts
Be Vietnam Pro and JetBrains Mono load from Google Fonts (`tokens/fonts.css`) — the codebase names Be Vietnam Pro but ships no font files (`src/assets/fonts/` is empty).
