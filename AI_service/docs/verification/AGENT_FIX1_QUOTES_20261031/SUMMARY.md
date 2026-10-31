# Đo lại 12 câu sai sau bản sửa tách câu (31/10/2026)

## Thay đổi (một biến)
- **Tách câu:** agent dùng `quote_blocks` (`workflows/agent_answer.py`).
  - Một danh sách bị tách ở ";" mà mục cuối mang mệnh đề dùng chung cho cả danh sách (", hồ sơ (bao) gồm:" hoặc ", thì") được gộp với câu mở đầu thành một [Q#].
  - Trong kho, thay đổi này chạm **25/14.294 đoạn (0,2%)**.
  - Luồng cũ không đổi.
- **Trace:** lưu đầy đủ từng lượt của model (`turn_outputs`, `turn_output`). Chỉ phục vụ chẩn đoán, không đổi hành vi.
- **Kiểm thử:** 2221 test unit xanh, ruff sạch.
- **Đường chạy và cấu hình:** giống lần đo đủ 50 câu ngày 31/10 (`AGENT_FULL50_20261031`). Server đã khởi động lại để nạp code mới.
- **Chi phí: 0,0955 USD** cho 12 câu.

## Kết quả (người vận hành chấm sơ bộ, tiêu chí nhị phân)
| Câu | Trước | Sau | Do bản sửa? |
|---|---|---|---|
| 043 | sai | **đạt**: người sản xuất trực tiếp → chứng từ chi trả + bảng kê 02/TNDN; tách riêng nhánh người bán lại | **Có.** Câu trích [C7] là câu đã gộp, gồm câu mở đầu, các nhóm và "hồ sơ gồm". |
| 031 | sai (lẫn mẫu) | **chờ chấm**: thống nhất Mẫu 02/TNDN; ngoài trường hợp được lập bảng kê thì phải có hóa đơn | **Có.** Trích câu đã gộp và không còn Mẫu 01/TNDN. Nhưng không còn nói rõ hộ tính trực tiếp dùng hóa đơn bán hàng hợp pháp. |
| 029 | lỗi rewrite | **đạt**: tách điều kiện GTGT và TNDN, ngưỡng 5 triệu đồng, cộng gộp trong ngày, hỏi số tiền | **Không.** Lần này bước rewrite chạy được; đây là dao động giữa các lần chạy. |
| 008 | sai | sai (vẫn không nói phía TNDN) | — |
| 021 | sai | sai (vẫn không nói xử lý chứng từ đã lập) | — |
| 022 | sai | sai (vẫn không kết luận kê khai, khấu trừ) | — |
| 023 | sai | sai | — |
| 025 | sai | sai | — |
| 032 | sai | sai (vẫn không có nhánh khai chung) | — |
| 036 | sai | sai (kho thiếu nguồn; câu trả lời đã nói rõ là thiếu nguồn) | — |
| 037 | sai | sai (vẫn không có quyết toán, ủy quyền) | — |
| 047 | sai | sai (vẫn không có đổi trả, chiết khấu) | — |

**Tổng:** 2/12 đạt (043 nhờ bản sửa, 029 nhờ dao động), cộng 1 câu chờ chấm (031).
- Ước tính trên cả bộ: 38 → **39–41/50**, tùy 031 và tùy việc rewrite ở 029 có ổn định hay không.
- Chưa chạy lại 38 câu đã đạt. Bản sửa chỉ đổi 25 đoạn trong kho, nên rủi ro làm hỏng câu đang đạt thấp, nhưng chưa được đo.

## Nhận xét
- Nhóm 2 của chẩn đoán (model không xét tới khía cạnh bắt buộc) **không đổi**: 008, 021, 022, 037, 047 sai giống hệt lần trước. Bản sửa không nhắm tới nhóm này, và kết quả xác nhận nhóm này cần một thay đổi riêng.
