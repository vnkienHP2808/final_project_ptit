# Thiết kế lại UI thử AI, 25/10/2026

Đối tượng: người làm kế toán và người thử AI thuế của SmallBiz Manager. Việc chính là đọc câu trả lời,
kiểm tra căn cứ và hỏi tiếp. Người dùng đã từ chối bản đầu vì hình thức và trải nghiệm chưa tốt.

## Skill áp dụng

- [frontend-design, Anthropic](https://github.com/anthropics/skills/tree/main/skills/frontend-design).
- [web-design-guidelines, Vercel](https://github.com/vercel-labs/agent-skills/tree/main/skills/web-design-guidelines).
- Đã đọc SKILL.md được cài bằng installer chính thức; hướng dẫn giao diện Vercel được lấy mới từ nguồn.
  Hai skill đã cài tại thư mục skills cá nhân, có thể dùng ở các lượt tiếp theo.

## Ý tưởng và kiểm tra trước khi viết UI

Chọn không gian đọc hồ sơ thuế: hội thoại và phần dẫn nguồn dùng cùng chiều rộng đọc, menu phiên
tách biệt rõ. Bản đầu có quá nhiều thanh nhỏ, chữ9–12px, màu xanh nhạt trên nền gần cùng màu;
người dùng phải đọc cả thông tin kỹ thuật trước khi gửi câu hỏi. Thay toàn bộ hệ thống chữ/màu/bố cục.

| Token | Giá trị | Vai trò |
|---|---|---|
| Ink | #15243B | Văn bản chính |
| Navy | #17283F | Menu phiên |
| Blue | #245CE5 | Hành động chính và nhãn nguồn |
| Canvas | #F5F7FB | Vùng làm việc |
| Paper | #FFFFFF | Hội thoại, biểu mẫu |
| Muted | #596A80 | Văn bản phụ có tương phản |

Font Be Vietnam Pro tự phục vụ, đủ dấu tiếng Việt; body15–16px, metadata12–13px, tiêu đề32–38px.
Chiều dài dòng hội thoại khoảng70–80 ký tự. Căn trái phần nội dung và gợi ý, dùng khoảng trắng
để phân cấp. Không dùng thêm dashboard KPI, chữ in hoa giãn rộng hoặc gradient trang trí.

```text
Phiên hội thoại | Hỏi đáp thuế               Ngữ cảnh / lịch sử
               | Mô phỏng / Kết quả cũ      Kịch bản
               | Nội dung đọc / gợi ý      | Nguồn khi mở
               |                           | Quote nguyên văn
               | Ô nhập + gửi câu hỏi      |
```

Tự rà trước triển khai: tránh thêm4 thẻ SaaS giống nhau chỉ để trang trí; dùng danh sách tình huống
như mục lục để dẫn vào hội thoại. Nhãn môi trường có một vị trí rõ, còn request/trace đi vào chẩn đoán.
Điểm nhấn nằm ở nhãn trích dẫn và hành động gửi, các yếu tố còn lại giữ yên tĩnh.

## Thay đổi UX phải có

- Nguồn mở cạnh chat trên desktop; trên mobile là dialog có focus/Escape.
- Ngữ cảnh dùng bản nháp trong dialog; đóng/hủy không thay dữ kiện đang dùng.
- Phản hồi tích cực lưu một thao tác; phản hồi cần rà có chỗ ghi chú.
- Phiên mới không tạo thêm hàng rỗng khi người dùng chưa gửi; nhãn chế độ/kịch bản không bị lẫn.
- Lỗi có thao tác sửa câu hỏi, không tự gọi lại model. Khóa API thật vẫn do server quyết định.
- Font15–16px, đích bấm đủ rộng, focus rõ, reduced motion, safe area, không cuộn ngang.
- Kiểm tra bàn phím, contrast tự động, desktop/mobile và các luồng HTTP cũ trước bàn giao.

## Phạm vi giữ nguyên

Chỉ thay UI thử, không đổi backend AI/gateway/corpus/prompt. Không gọi model trả phí.
Giữ mock/replay có nhãn và giữ backlog đo/tối ưu. Bản đầu đã sao lưu ngoài repo trước khi chỉnh.

## Kết quả sau triển khai

- `src/features/chat/ContextDialog.tsx:5` — giữ thay đổi trong bản nháp, hủy không đổi ngữ cảnh.
- `src/features/chat/SourceDrawer.tsx:24` — nguồn cạnh chat ở desktop; Escape ưu tiên dialog đang mở.
- `src/features/chat/RichAnswer.tsx:5` — Markdown và nguồn bấm được, chặn raw HTML/ảnh.
- `src/features/chat/useWorkspace.ts` — tạo phiên khi gửi, không cuộn trang chào xuống cuối;
  khôi phục focus desktop sau phản hồi, không cuộn hội thoại khi lưu feedback.
- `src/styles.css` — đã sửa các màu chữ phụ bị axe phát hiện thiếu tương phản;
  không loại kiểm tra color-contrast. Nhãn select vẫn tồn tại khi label bị thu gọn trên màn nhỏ.
- Build/typecheck đạt.13 E2E đạt25,4s; axe0 lỗi được phát hiện trong3 trạng thái đã quét.
  Bản build cùng gateway tắt live kiểm tra thành công. Không chạy model thật.
- Đã xem ảnh desktop/mobile và nguồn; bỏ biểu tượng trang trí trên màn chào để nội dung không bị che
  ở mép vùng cuộn. Bản trước và bằng chứng trước giữ riêng, không thay lịch sử thực nghiệm.

Ảnh hiện tại: `docs/screenshots/ai-test-ui-v2-*.png`.
Bằng chứng: `docs/verification/AI_TEST_UI_REDESIGN_20261025.json`.

## Rà soát cuối và nghiệm thu

- `src/Workspace.tsx:61` — bổ sung tên truy cập cho nút ngữ cảnh khi mobile ẩn chữ.
- `src/features/chat/useWorkspace.ts:281` — giữ tên phiên theo câu đầu để tìm lại sau khi hỏi tiếp.
- `src/features/chat/useWorkspace.ts:127` — cuộn bằng JavaScript tôn trọng reduced motion.
- `tests/chat.spec.ts:334` — quét thêm home320/768px; kiểm tra controls không ra ngoài viewport.
- `tests/chat.spec.ts:379` — quote dài giữ đủ nội dung và nút quay lại khi đổi320/768/1200px.

Hai ca nhãn mobile/tên phiên thất bại trước sửa và đạt sau sửa. Bản cuối: build/typecheck đạt,
16 E2E đạt31,4s; axe0 lỗi phát hiện trên5 trạng thái. Smoke bản build8010 đạt, live=false.
Đối chiếu186 file mã AI/eval và dependency với protocol trước UI: không đổi; gateway/client/fixture
cũng giữ hash. Chỉ chạy kiểm tra UI, không chạy lại integration DB hoặc đánh giá model.
Bằng chứng nghiệm thu riêng: `docs/verification/AI_TEST_UI_CLOSEOUT_20261025.json`.
