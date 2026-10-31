# Đo 5 câu nhóm "khía cạnh bắt buộc" sau thay đổi aspects (01/11/2026)

## Thiết lập
- **Code:** spec `docs/specs/2026-10-31-agent-aspects-design.md`, gồm các bản sửa sau review: bỏ cụm trùng tiêu chí chấm, khía cạnh đã tìm thì ghi `missing`, `searches_done` cộng dồn. 2235 test unit xanh.
- **Đường chạy và cấu hình:** giống `AGENT_FULL50_20261031`, qua BE ở cổng 8001; server đã khởi động lại.
- **Câu đo:** 008, 021, 022, 037, 047.
- **Chi phí: 0,0392 USD.**

## Kết quả (người vận hành chấm, tiêu chí nhị phân)
| Câu | Độ trễ | Checker | Lượt tìm (truy vấn từ khía cạnh) | Khía cạnh model khai | Kết quả |
|---|---|---|---|---|---|
| 008 | 44,3 s | chạy | 2 (0) | asked, condition, procedure, đều có nguồn. **Không khai other_obligation (TNDN).** | sai: vẫn không có phía TNDN |
| 021 | 23,1 s | chạy | 0 (0) | asked, condition, other_obligation, đều có nguồn. **Không có khía cạnh xử lý hóa đơn đã lập.** | sai |
| 022 | 39,8 s | chạy | 1 (0) | filing: đã tìm, không có nguồn, `search=null` (đúng quy tắc mới) | sai: không kết luận kê khai, khấu trừ |
| 037 | 42,2 s | chạy | 1 (0); lượt 2 bị cắt vì thời gian | other_obligation khai `search` về biểu mẫu người phụ thuộc. **Không có khía cạnh quyết toán, ủy quyền.** | sai |
| 047 | 50,1 s | **bỏ vì hết giờ** | 2 (0) | asked không có nguồn; các procedure đều về đối chiếu. **Không có khía cạnh đổi trả, chiết khấu.** | sai |

**Tổng: 0/5 cải thiện.**

## Kết luận
- **Cơ chế chạy đúng về kỹ thuật:** khai `aspects`, quy tắc `search=null` sau khi đã tìm, cắt theo thời gian.
- Nhưng **không lượt tìm nào sinh ra từ khía cạnh** (`from_aspects` = 0 ở cả 5 câu).
  - Model chỉ khai những khía cạnh nó đã có nguồn hoặc đã tự đề nghị tìm.
  - Khía cạnh bị chấm thiếu (TNDN ở 008, hóa đơn đã lập ở 021, quyết toán ở 037, đổi trả và chiết khấu ở 047) **không xuất hiện trong danh sách khía cạnh**.
- Bắt model tự liệt kê theo danh mục không làm nó nghĩ ra khía cạnh mà nó vốn không nghĩ tới. Vấn đề nằm ở **phán đoán của model về những gì cần trả lời**, không nằm ở việc thiếu bước tìm.
- **Chi phí phụ:** đầu ra dài hơn. 4/5 câu chạy 39–50 s; 047 bị bỏ checker; 037 bị cắt lượt tìm thứ hai.
