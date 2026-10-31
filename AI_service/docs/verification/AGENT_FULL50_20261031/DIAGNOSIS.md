# Chẩn đoán 12 câu không đạt, agent answer (31/10/2026)

**Cách làm:** chỉ đọc trace của lần đo và kho văn bản (truy vấn chỉ đọc), không gọi model, chi phí 0. Với mỗi câu:
- xác định đoạn luật quyết định theo `check` và lý do chấm;
- xem đoạn đó có nằm trong ngữ cảnh model đã đọc hay không (ngữ cảnh ban đầu cộng các đoạn tìm thêm);
- xem model đã tìm những gì.

## Bảng phân loại
| Nhóm nguyên nhân | Câu | Bằng chứng |
|---|---|---|
| **1. Tách câu làm sai nghĩa danh sách liệt kê** | 031, 043 | TT 20/2026 Điều 3 khoản 13 điểm a có trong ngữ cảnh ở cả hai câu (C8). Bộ tách câu `source_quote_blocks_v2` cắt danh sách tại ";". Các nhóm người bán nằm ở Q3–Q6, còn mệnh đề chung "hồ sơ gồm: chứng từ chi trả… bảng kê Mẫu 02/TNDN" dính vào cuối Q7, tức là nhóm cuối (hộ dưới ngưỡng). Model gán bộ hồ sơ chỉ cho nhóm cuối, nên 043 báo "nguồn không nêu" cho người sản xuất trực tiếp, còn 031 lẫn sang Mẫu 01/TNDN. |
| **2. Model không xét tới khía cạnh bắt buộc nên không tìm** | 008, 021, 022, 037, 047 | Danh sách `cases` của model chỉ có các khía cạnh đã có nguồn, không có khía cạnh bị chấm thiếu, nên cũng không có truy vấn tìm cho khía cạnh đó. 008: không tìm phía TNDN (TT 20/2026 Điều 3 khoản 9 điểm g không có trong ngữ cảnh). 037: hai lượt đều tìm người phụ thuộc, không tìm quyết toán hay ủy quyền. 021 và 022: không tìm lượt nào. 022 còn bỏ qua C3 (91/2026 Điều 10 khoản 6–7 về kỳ kê khai hóa đơn điều chỉnh) dù đoạn này đã có trong ngữ cảnh. 047: một lượt tìm, không có truy vấn về đổi trả hay chiết khấu. |
| 3. Truy hồi xếp hạng trượt dù truy vấn đúng | 032 | Truy vấn lượt 2 nhắm đúng "khai thuế GTGT tại trụ sở khi chi nhánh khác tỉnh không khai riêng", nhưng nhận về 89/2026 Điều 19 khoản 3 điểm d thay vì khoản 2 điểm a, c. |
| 4. Kho thiếu nguồn | 036 | Trong kho không có quy định TNCN về đồng phục cấp bằng hiện vật. 253/2026 Điều 8 chỉ có điểm đ về khoán chi; tìm "trang phục" + "hiện vật" chỉ ra chi phí TNDN (19/VBHN Điều 10). |
| 5. Có nguồn nhưng tổng hợp chưa đủ | 023, 025 | 023: có Luật Kế toán Điều 18, 24 và TT 99/2025 về bình quân, nhưng không tách hồ sơ bắt buộc với hồ sơ hỗ trợ. 025: có TT 20/2026 Điều 3 khoản 6–9; trong TT 20/2026 không tìm thấy chữ "hao hụt" hay "thiếu hụt", nên cần người dùng xác nhận đoạn quyết định. |
| 6. Lỗi bước rewrite | 029 | `context_resolution_unavailable`, lặp lại ở cả ba lần đo. |

## Mức độ rộng của nhóm 1 trong kho
- Có 14.050 đoạn luật đang dùng (dưới 2000 token).
- 42% đoạn có mục liệt kê bị tách ở ";". Riêng việc này không sai, vì model vẫn đọc các mục theo đúng thứ tự.
- Dạng gây hại, tức mục cuối mang một mệnh đề dùng chung (", hồ sơ gồm…", ", thì…"): khoảng **41 đoạn (0,3%)** theo heuristic. Hẹp nhưng là lỗi cơ chế có thật. Nó ảnh hưởng cả checker, vì checker cũng chỉ thấy từng câu trích riêng lẻ.

## Hạn chế của chẩn đoán
- Trace chỉ lưu 500 ký tự đầu của mỗi lượt model, nên không đọc được đầy đủ `cases` và `missing` của từng lượt. Kết luận ở nhóm 2 dựa trên phần `cases` đọc được, cộng với các truy vấn tìm đã ghi đầy đủ trong `agent_searches`.
- Đoạn quyết định do người vận hành xác định, chưa có chuyên gia thuế xác nhận.
