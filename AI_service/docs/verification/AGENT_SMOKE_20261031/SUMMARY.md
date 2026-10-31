# Smoke agent answer qua BE (31/10/2026)

## Thiết lập
- **Đường chạy:** `scripts/run_multiturn_chat.py` gọi AI service ở cổng 8001. Trên đường này rewrite, JEV, bộ nhớ hội thoại đều chạy thật, giống như khi BE gọi.
- **Cấu hình**, đặt qua biến môi trường, không sửa `.env`:
  - trả lời: gpt-6-luna; kiểm: deepseek-v4.1-flash;
  - intent và missing_info: gpt-5-nano; rewrite, classify, explain: gemini-2.5-flash;
  - các cờ CONTEXTUAL_CLARIFICATION, PER_PART_DECISION, CASE_RESOLUTION, LATENCY_OPTIMIZATION và **AGENT_ANSWER** bật;
  - hạn 55 s; ngưỡng ước tính mặc định: một lượt gọi model 10 s, lượt tìm 5 s, checker 6 s, chừa 2 s.
- **Kịch bản:** 4 câu một lượt (009, 022, 006, 039) và 1 hội thoại hai lượt (004, rồi người dùng trả lời "Đây là chiết khấu thương mại ghi trên hóa đơn.").
- **Chi phí: 0,0406 USD.**

## Kết quả (người vận hành chấm sơ bộ)
| Câu | status | Độ trễ | Agent | Chấm |
|---|---|---|---|---|
| 009 | answered, có hỏi thêm + 2 lựa chọn | 16,0 s | 1 lượt, checker không gắn cờ | đạt |
| 022 | answered | **51,3 s** | 3 lượt (2 lượt tìm), checker gắn 1 cờ, model sửa xong | đạt |
| 006 | answered, có hỏi thêm + 2 lựa chọn | **53,1 s** | lượt 3 hết giờ (bound 19 s) nên dùng lượt 2; **checker bị bỏ vì hết giờ** → caveat "chưa kiểm tra" | đạt về nội dung |
| 039 | answered | **53,1 s** | 2 lượt (1 lượt tìm), checker gắn 1 cờ, **lượt sửa hết giờ** → caveat "chưa được xem lại" | đạt về nội dung (giống spike 2) |
| 004, lượt 1 | answered, có hỏi thêm + 2 lựa chọn (C1, C7) | 21,7 s | 2 lượt (1 lượt tìm) | đạt |
| 004, lượt 2 | answered | 14,6 s | 1 lượt; có `conversation_resolution` và `conversation_fact` | **đạt: nối đúng yêu cầu cũ**, chỉ trả lời nhánh chiết khấu thương mại |

## Quan sát
- **Luồng thật chạy đúng:**
  - không có câu nào `deadline_exceeded`;
  - không statement nào bị code loại;
  - lựa chọn hỏi lại đều trỏ tới câu nguồn có thật;
  - hội thoại hai lượt nối đúng.
- **Độ trễ là rủi ro chính.** 3/5 lượt nằm trong khoảng 51–53 s.
  - Phần trước agent (classify, rewrite, truy hồi) mất khoảng 5–6 s.
  - Mỗi lượt Luna mất 8–19 s, chậm hơn ước tính 10 s.
  - Cơ chế giới hạn thời gian đã giữ được câu trả lời, nhưng phải bỏ checker (006) hoặc bỏ lượt sửa (039). Ở các câu chậm, chất lượng kiểm chứng vì thế giảm.
- **Cần lưu ý:** trường `clarification_field` là trường nội bộ, không xuất hiện trong `ChatResponse` (đúng thiết kế). Bộ nhớ hội thoại vẫn đọc được nó, như lượt 2 của 004 cho thấy.
