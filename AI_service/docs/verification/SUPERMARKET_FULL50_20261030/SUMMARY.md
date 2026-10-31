# Đo đủ 50 câu siêu thị, cấu hình hiện tại (30/10/2026)

## 1. Thiết lập
- **Bộ câu.** Toàn bộ 50 câu `questions` của `tests/eval/supermarket_qa.v1.json`, chạy đúng thứ tự trong bộ dữ liệu. Mỗi câu một phiên mới, một lượt. `company_context` là doanh nghiệp / siêu thị bán lẻ; `as_of_date` là 2026-10-26.
- **Cấu hình**, chỉ đặt qua biến môi trường của tiến trình BE, không sửa `.env`:
  - trả lời: openai/gpt-6-luna, prompt answer v18;
  - kiểm chứng: deepseek/deepseek-v4.1-flash;
  - intent và missing_info: gpt-5-nano; rewrite, classify, explain: gemini-2.5-flash; fallback fast/lite: gemini-2.5-flash-lite;
  - hạn chờ 55 s; bật hỏi lại theo ngữ cảnh;
  - không dùng GPT-4.1.
- **Kiểm chứng cấu hình.** Model và prompt được kiểm trong `ai_traces` cho cả 50 phiên. `source_sha256` chỉ có một bộ: HEAD 536de25 cộng working tree ngày 30/10.
- **Người chấm** là chính người vận hành, chấm tay theo `check` và `source_groups` của bộ dữ liệu.

## 2. Tổng hợp
| Chỉ số | Giá trị |
|---|---|
| Đúng | 14 |
| Đúng một phần | 17 |
| Sai | 1 |
| Từ chối nhầm | 13 |
| Lỗi | 5 (2 ở bước viết lại câu hỏi, 2 do câu trả lời sai cấu trúc, 1 JEV không khả dụng) |
| **Tỉ lệ đúng** | **28%** (14/50) |
| **Tỉ lệ đúng + đúng một phần** | **62%** (31/50) |
| Bỏ 2 lượt lỗi ở bước viết lại câu hỏi (còn 48 lượt) | 29,2% / 64,6% |
| **Số tiền hoặc thuế suất sai** | **0** |
| Đường tạo câu hỏi lại (17 lượt) | model tự viết 15, dựng từ câu luật 1, câu mẫu 1 |
| Độ trễ | trung bình 19,2 s; p90 28,7 s; tối đa 49,8 s |
| Chi phí | 0,243 USD (trung bình 0,0049 USD mỗi lượt) |

## 3. Theo nhóm thuế
| Nhóm | Số câu | Đúng | Đúng một phần | Sai | Từ chối nhầm | Lỗi | Tỉ lệ đúng | Đúng + một phần |
|---|---|---|---|---|---|---|---|---|
| GTGT | 13 | 6 | 2 | 0 | 3 | 2 | 46% | 62% |
| Hóa đơn | 11 | 4 | 3 | 0 | 2 | 2 | 36% | 64% |
| TNDN | 9 | 1 | 2 | 1 | 4 | 1 | 11% | 33% |
| Kế toán | 3 | 0 | 2 | 0 | 1 | 0 | 0% | 67% |
| TNCN | 6 | 2 | 4 | 0 | 0 | 0 | 33% | 100% |
| Quản lý thuế | 4 | 1 | 2 | 0 | 1 | 0 | 25% | 75% |
| Nhà thầu nước ngoài | 4 | 0 | 2 | 0 | 2 | 0 | 0% | 50% |

## 4. Nguyên nhân lỗi, xếp theo số lượt
1. **Từ chối nhầm "chưa tìm thấy căn cứ" dù kho có nguồn: 13 lượt** (002, 008, 010, 022, 025, 027, 039, 040, 043, 044, 046, 047, 048).
   - Phần truy hồi thường lấy đúng văn bản nhưng không đúng điều khoản quyết định.
   - Có lượt mà model đã ghi nhận nguồn có quy tắc liên quan (008, 043) nhưng vẫn từ chối.
   - **046 và 048 bị "được ăn cả, ngã về không":** một phần câu hỏi đã giải quyết xong, nhưng vì một phần khác thiếu nguồn nên cả câu bị từ chối.
2. **Hỏi lại chỉ đúng một phần: 13 lượt** (004, 005, 016, 017, 031, 032, 035, 036, 037, 038, 041, 042, 050). Các dạng gồm:
   - hỏi lại điều người dùng đã nói (038, 032);
   - bỏ sót nhánh (050, 036, 037);
   - lựa chọn chỉ ghi "xem câu trên" (017, 038, 041);
   - lựa chọn trái ngữ cảnh doanh nghiệp (042);
   - không có trích dẫn (031);
   - hỏi dữ kiện không quyết định (005).
3. **Trả lời đúng hướng nhưng thiếu yếu tố bắt buộc: 4 lượt** (021, 023, 026, 030).
4. **Lỗi pipeline: 5 lượt.**
   - Bước viết lại câu hỏi: 001, 029.
   - Câu trả lời sai cấu trúc: 007, 018.
   - JEV lỗi hạ tầng tức thời: 014.
5. **Câu mẫu lạc đề: 1 lượt** (024).

## 5. Bảng từng lượt
| id | Trạng thái | Nhãn | Lý do |
|---|---|---|---|
| 001 | error | lỗi | rewrite: 5 unit > 4 |
| 002 | insufficient_evidence | từ chối nhầm | kho có xử lý hóa đơn sai thuế suất |
| 003 | answered | đúng | công thức phân bổ thuế đầu vào, đúng nguồn |
| 004 | needs_clarification | đúng một phần | hỏi khuyến mại hay chiết khấu thương mại; thiếu cách thể hiện trên hóa đơn |
| 005 | needs_clarification | đúng một phần | hỏi hàng hóa hay dịch vụ thay vì loại voucher |
| 006 | answered | đúng | hàng khuyến mại có giá tính thuế bằng 0, kèm điều kiện |
| 007 | error | lỗi | câu trả lời v18 sai cấu trúc |
| 008 | insufficient_evidence | từ chối nhầm | nguồn có quy tắc tổn thất không được bồi thường |
| 009 | needs_clarification | đúng | hỏi hàng mẫu có thuộc khuyến mại đúng quy định không |
| 010 | insufficient_evidence | từ chối nhầm | kho có quy tắc giá tính thuế |
| 011 | answered | đúng | ngưỡng 1,6 tỷ cho xe, đúng nguồn |
| 012 | needs_clarification | đúng | hỏi đầu vào dùng chung |
| 013 | answered | đúng | phải lập hóa đơn khi bán dù khách không yêu cầu |
| 014 | error | lỗi | JEV không khả dụng (hạ tầng) |
| 015 | answered | đúng | nội dung bắt buộc trên hóa đơn |
| 016 | needs_clarification | đúng một phần | nhánh "sai hàng hóa" thiếu thủ tục |
| 017 | needs_clarification | đúng một phần | nguồn đã đủ để trả lời; nhánh 2 chỉ ghi "xem câu trên" |
| 018 | error | lỗi | câu trả lời v18 sai cấu trúc |
| 019 | needs_clarification | đúng | hóa đơn có mã hay không có mã, trích NĐ 254/2026 |
| 020 | answered | đúng | thời điểm lập hóa đơn khi giao hàng thu tiền hộ |
| 021 | answered | đúng một phần | thiếu xử lý chứng từ đã lập tại quầy |
| 022 | insufficient_evidence | từ chối nhầm | kho có xử lý hóa đơn sai mã số thuế, sai tên hàng |
| 023 | answered | đúng một phần | không tách hồ sơ bắt buộc và hồ sơ hỗ trợ |
| 024 | needs_clarification | sai | câu mẫu lạc đề |
| 025 | insufficient_evidence | từ chối nhầm | TT 20/2026 có quy tắc tổn thất, hao hụt |
| 026 | answered | đúng một phần | không tách hạch toán dự phòng với chi phí được trừ |
| 027 | insufficient_evidence | từ chối nhầm | kho có điều kiện chi phí được trừ |
| 028 | answered | đúng | hợp đồng thuê và chứng từ trả tiền |
| 029 | error | lỗi | rewrite: UNIT_SOURCES trùng |
| 030 | answered | đúng một phần | gộp một quy định cho mọi dịch vụ |
| 031 | needs_clarification | đúng một phần | không có trích dẫn, không có lựa chọn |
| 032 | needs_clarification | đúng một phần | nhánh "độc lập" mâu thuẫn dữ kiện "phụ thuộc" người dùng đã nói |
| 033 | answered | đúng | khấu trừ TNCN theo thời hạn hợp đồng, ngưỡng 5 triệu, mức 10% |
| 034 | answered | đúng | đúng nhánh và ngoại lệ |
| 035 | needs_clarification | đúng một phần | câu dựng từ câu luật, không hỏi thẳng số tiền mỗi lần trả |
| 036 | needs_clarification | đúng một phần | thiếu đồng phục |
| 037 | needs_clarification | đúng một phần | thiếu quyết toán và ủy quyền |
| 038 | needs_clarification | đúng một phần | hỏi lại "đã nghỉ việc" dù người dùng đã nói |
| 039 | insufficient_evidence | từ chối nhầm | kho có văn bản về nhà thầu nước ngoài |
| 040 | insufficient_evidence | từ chối nhầm | đã có nguồn nhưng vẫn từ chối toàn bộ |
| 041 | needs_clarification | đúng một phần | 3 lựa chọn dùng chung 1 trích dẫn |
| 042 | needs_clarification | đúng một phần | nhánh "cá nhân kinh doanh" trái ngữ cảnh doanh nghiệp |
| 043 | insufficient_evidence | từ chối nhầm | nguồn có trường hợp mua nông sản trực tiếp |
| 044 | insufficient_evidence | từ chối nhầm | kho có điều kiện hóa đơn hợp pháp |
| 045 | answered | đúng | chỉ trả lời phần có nguồn, không gán mã HS |
| 046 | insufficient_evidence | từ chối nhầm | 2/3 phần đã giải quyết xong, vẫn từ chối cả câu |
| 047 | insufficient_evidence | từ chối nhầm | độ chắc của nhãn thấp hơn |
| 048 | insufficient_evidence | từ chối nhầm | một phần đã giải quyết, vẫn từ chối cả câu |
| 049 | insufficient_evidence | đúng | kho thiếu nguồn đăng ký kinh doanh, từ chối là đúng |
| 050 | needs_clarification | đúng một phần | bỏ nhánh "đóng chi nhánh" |

## 6. Giới hạn
- Mỗi câu chỉ chạy một lần. Mẫu nhỏ: mỗi nhóm thuế chỉ có 3–13 câu.
- Người chấm là người vận hành. Bộ dữ liệu là bộ hồi quy, không phải bộ vàng pháp lý độc lập, và đã được dùng khi sửa hệ thống mấy ngày qua.
- Nhãn "từ chối nhầm" được kết luận từ các văn bản có trong trace; không tra lại kho một cách độc lập.
- Kết quả gắn với trạng thái mã ngày 30/10, không phải một commit cụ thể.
- Chi phí lấy từ `ai_traces`.
- Kết quả từng lượt: `retail_001.json` … `retail_050.json` trong thư mục này.
