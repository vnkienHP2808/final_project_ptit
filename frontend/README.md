# Frontend — SmallBiz Manager

Giao diện web của hệ thống quản lý SME tích hợp AI hỗ trợ nghiệp vụ thuế. Gọi API của backend Spring Boot (`/api`).

## Bắt đầu nhanh

```bash
npm install
cp .env.example .env
npm run dev              # http://localhost:3000
```

Cần backend chạy ở `localhost:8080`. Chi tiết: [docs/08-environment.md](docs/08-environment.md).

## Script

| Lệnh | Việc |
|---|---|
| `npm run dev` | Dev server cổng 3000 |
| `npm run build` | Type-check + build production |
| `npm run preview` | Xem thử bản build |
| `npm run lint` | ESLint |

## Stack

React 18.3 · TypeScript 5.8 · Vite 6.3 · Ant Design 5.26 · Tailwind CSS 4.1 · react-router-dom 6.30 · axios 1.10 · react-hook-form 7.58 · dayjs

## Cấu trúc

```
src/
├── app/          # index.tsx, router.tsx, layout/, pages/, styles/
├── assets/       # fonts/, images/
└── shared/       # components/, context/, hook/, services/, types/, utils/
```

Giải thích đầy đủ: [docs/01-project-structure.md](docs/01-project-structure.md).

## Tài liệu

- [docs/FE_CONVENTIONS.md](docs/FE_CONVENTIONS.md) — quy tắc bắt buộc và tóm tắt toàn bộ quy ước (đọc đầu tiên)
- [docs/00-index.md](docs/00-index.md) — mục lục tài liệu chi tiết

## Quy tắc ngắn

- Nhánh `feature/<ten>-uc<so>` cắt từ `dev`, merge qua PR.
- Chỉ stage file trong `frontend/`, không `git add .`.
- Chạy `npm run lint` và `npm run build` trước khi mở PR.
