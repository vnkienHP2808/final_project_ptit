# Đo lại 13 câu từ chối nhầm với quyết định theo từng phần (30/10/2026)

## 1. Thiết lập
- **Bộ câu.** 13 câu bị từ chối nhầm trong `SUPERMARKET_FULL50_20261030`: 002, 008, 010, 022, 025, 027, 039, 040, 043, 044, 046, 047, 048. Mỗi câu một phiên mới, một lượt. Ngữ cảnh doanh nghiệp và `as_of_date` 2026-10-26 giống đợt 50 câu.
- **Cấu hình.** Giữ nguyên đợt 50 câu (answer `openai/gpt-6-luna`, verify `deepseek/deepseek-v4.1-flash`, intent/missing_info `gpt-5-nano`, rewrite/classify/explain `gemini-2.5-flash`, hạn 55 s, hỏi lại theo ngữ cảnh). Chỉ đổi một biến: `TAX_QA_PER_PART_DECISION_ENABLED=true` (rewrite v19, answer v19, support v18).
  - Các giá trị này chỉ đặt qua biến môi trường của BE đo ở cổng 8001; không sửa `.env`.
- **Chấm.** Chấm đúng/sai theo `check` của bộ dữ liệu. Đúng một phần tính là sai.

## 2. Kết quả
| Chỉ số | Trước (FULL50) | Sau |
|---|---|---|
| Đạt | 0/13 | **1/13** (043; ca sát ngưỡng, xem bảng) |
| Từ chối toàn bộ | 13 | 2 (010, 025) |
| Lỗi pipeline | 0 | 2 lần đầu (022, 047), **0 sau bản sửa trích dẫn** (§4) |
| Số tiền / thuế suất sai | 0 | 0 |
| Chi phí | – | 0,0788 USD lần đầu + 0,0157 USD chạy lại 022/047 |

**Kết luận.** Cơ chế theo từng phần hoạt động: số câu từ chối toàn bộ giảm từ 13 xuống 2; câu nhiều phần (040, 046, 048) đã trả lời các phần có căn cứ. Tuy vậy, tỉ lệ đạt gần như không đổi. Phần lớn các câu vẫn thiếu đúng điều khoản quyết định (truy hồi), hoặc hỏi lại thay vì nêu quy tắc chung.

## 3. Từng câu
| Câu | Kết quả | Lý do |
|---|---|---|
| 002 | Sai | Hỏi "lô gồm sản phẩm nào" thay vì nêu cách xử lý hóa đơn ghi sai thuế suất. Nguồn lấy về là điều khoản khai thuế theo từng mức (truy hồi). |
| 008 | Sai | Hỏi đúng dữ kiện "có được bồi thường không", nhưng phương án 2 là "xem câu trên". Thiếu điều kiện chứng minh tổn thất và phần phân biệt VAT/TNDN. |
| 010 | Sai | Vẫn từ chối; truy hồi chỉ lấy 1 đoạn (Điều 44 NĐ 252/2026), kể cả sau lần bổ sung. |
| 022 | Sai | Lần đầu: lỗi cấu trúc (§4). Chạy lại: hỏi "tên hàng sai có phải sai quy cách" với hai nhánh có trích dẫn. Không trả lời trước phần mã số thuế sai dù đã rõ; dòng lý do sai ("theo thành phần, công dụng của hàng"); có "xem câu trên". |
| 025 | Sai | Vẫn từ chối. |
| 027 | Sai | Câu hỏi quy tắc chung nhưng lại hỏi lại "có hồ sơ chứng minh không". |
| 039 | Sai | Hỏi hình thức dịch vụ POS mà không nêu trước rằng thuế nhà thầu phát sinh; có "xem câu trên". |
| 040 | Sai | Trả lời phần chứng từ thanh toán. Phần nghĩa vụ thuế ghi "còn thiếu", nhưng kho có nguồn thuế nhà thầu/nền tảng số (truy hồi). |
| 043 | **Đạt** (sát ngưỡng) | Hỏi đúng dữ kiện quyết định (người sản xuất trực tiếp hay trường hợp khác), có hai nhánh trích nguyên văn. Chưa tách hồ sơ thuế/kế toán với yêu cầu nguồn gốc chuyên ngành. |
| 044 | Sai | Trả lời về dự phòng giảm giá hàng tồn kho, lạc ý hỏi (truy hồi). |
| 046 | Sai (gần đạt) | Trả lời có căn cứ đủ ba phần hóa đơn, giá tính GTGT, chi phí TNDN. Chưa phân biệt quà tặng với khuyến mại. |
| 047 | Sai | Lần đầu: lỗi cấu trúc (§4). Chạy lại: trả lời về hạch toán tiền gửi ngân hàng (lạc ý); câu hỏi lại theo mẫu dựng từ câu luật. |
| 048 | Sai | Phần đăng ký kinh doanh đúng (địa điểm hay chi nhánh, 10 ngày) và hỏi đúng hình thức. Phần cơ quan thuế ghi "còn thiếu", nhưng kho có nguồn đăng ký thuế (truy hồi). |

## 4. Lỗi đã sửa trong đợt: câu luật có sẵn dấu "..." bị coi là trích ghép
- **Triệu chứng.** 022 và 047 trả về `answer_contract_invalid`: "Applicability conditions require an exact quote from a supplied source label".
- **Nguyên nhân.** Đây là cơ chế dùng chung, có từ trước bản per-part. `quote_in_source` từ chối mọi trích dẫn có "..." ở giữa. Nhưng có câu luật tự chứa "..." trong nguyên văn, ví dụ "(nếu số liệu của kế toán lớn hơn số liệu của ngân hàng,...)". Hệ thống vẫn đưa những câu này cho model làm lựa chọn [Q#], model chọn đúng câu luật, rồi bị đánh là không nguyên văn.
- **Sửa** (`domain/citations.py`):
  - `quote_in_source` chấp nhận chuỗi trích khi chính chuỗi đó, kể cả dấu "...", có nguyên văn trong nguồn. Kiểu ghép "A ... B" mà nguồn không có nguyên văn vẫn bị chặn như cũ.
  - Hàm chia khối [Q#] dùng `joinable_in_source` giữ quy tắc cũ, nên đánh số [Q#] không đổi. Đã kiểm: 16 và 10 khối trên hai đoạn của sự cố, như trước.
  - Test `test_an_ellipsis_the_source_itself_contains_is_quoted_verbatim`. `tests/unit` 2096 passed, ruff sạch.
- **Còn lại, chưa sửa.** Vài khối rất ngắn ("ngày...", "thuế suất;") vẫn được đưa làm lựa chọn nhưng ngắn hơn ngưỡng tối thiểu nên không bao giờ hợp lệ. Lỗi này có từ trước; sửa sẽ làm lệch đánh số [Q#].

## 5. Nguyên nhân còn lại, xếp theo số câu
1. **Truy hồi không lấy được điều khoản quyết định: 7 câu** (002, 010, 025, 044, 047, phần thuế của 040 và 048).
2. **Hỏi lại thay vì nêu quy tắc chung trước: 4 câu** (027, 039, 022, 002). Đây là câu hỏi chung, hoặc đã có một phần đủ căn cứ, nhưng model chọn `missing_facts` và không nêu điều đã xác định được, trái nguyên tắc "chọn i".
3. **Lỗi hiển thị câu hỏi lại:**
   - "xem câu trên" (008, 022, 039);
   - dòng lý do theo mẫu không khớp (022);
   - câu hỏi dựng từ câu luật theo mẫu (047);
   - caveat "Phần trả lời còn thiếu" nêu cả phần đã trả lời (047, 048).
4. **Thiếu yếu tố bắt buộc: 1 câu** (046: phân biệt quà tặng/khuyến mại).

## 6. Đợt sửa nhóm 2 và 3, đo lại 8 câu (30/10/2026)
- **Sửa (code dùng chung, không có câu trả lời viết sẵn):**
  - Nhóm 2, nguyên nhân gốc: ở 002, 022, 027 và 043, lớp code "chặn chọn nhánh" (`per_part.violating_claims`) đã loại hết nhận định, kể cả câu nêu quy tắc dạng "Nếu… thì…". Điều này trái với §3.1 của spec. Đã sửa: nhận định mở đầu bằng "Nếu", "Trường hợp" hoặc "Khi" và không có `application` thì được giữ. Checker vẫn kiểm `depends_on_unknown`, và lời dặn của checker đã được thêm ý này.
  - Prompt v19 (`PER_PART_ANSWER_STYLE`): trước khi hỏi, nêu từng nhánh theo đúng điều kiện của nguồn. Câu hỏi về nguyên tắc chung thì trả lời bằng quy tắc, không hỏi lại.
  - Nhóm 3:
    - Các lựa chọn dùng chung một câu luật được gộp vào một dòng; bỏ "xem câu trên".
    - Dòng lý do không còn dựng từ tên field.
    - Không báo "hỏi tiếp sau" cho phần đang chờ chính dữ kiện vừa hỏi.
    - Caveat "Phần trả lời còn thiếu" không còn nêu những phần đã có câu hỏi hoặc dòng thiếu nguồn riêng.
  - Spec §3.1 đã cập nhật. `tests/unit` 2100 passed, ruff sạch.
- **Đo:** 002, 008, 022, 027, 039, 047, 048, cộng 043 để kiểm hồi quy. Cấu hình như §1, file `retail_{id}_g23.json`. Chi phí **0,0618 USD**.

| Câu | Kết quả | Ghi chú |
|---|---|---|
| 002 | Sai | Đã nêu quy tắc (thuế suất theo từng hàng; không xác định được thì áp mức cao nhất). Chưa nêu cách xử lý hóa đơn sai. Câu hỏi lại dựng từ câu luật theo mẫu và trỏ tới câu luật về khu phi thuế quan, lạc đề. |
| 008 | Sai | Hiển thị đúng (không còn "xem câu trên"), nhưng hỏi mục đích sử dụng; vẫn thiếu điều kiện chứng minh tổn thất và phần phân biệt VAT/TNDN. |
| 022 | Sai | Không còn hỏi lại; trả lời phần sai mã số thuế. Thiếu nhánh "chỉ sai tên hàng". |
| 027 | Sai | Không còn hỏi lại; nêu điều kiện chung và mốc 5 triệu cho cả ba loại khoản chi. Chưa phân biệt khuyến mại với quà tặng; câu lặp lại. |
| 039 | Sai | Hiển thị đã gộp nhánh. Vẫn chỉ hỏi, chưa nêu rằng thuế nhà thầu phát sinh. |
| 043 | Đạt (sát ngưỡng) | Giống lần trước, không hồi quy. |
| 047 | Sai | Lần này đúng chủ đề: đối chiếu từng giao dịch POS với hóa đơn và với sao kê ngân hàng. Chưa phân biệt doanh thu với dòng tiền, đổi trả và chiết khấu. |
| 048 | Sai | Khẳng định "cửa hàng là địa điểm kinh doanh" trong khi chưa biết hình thức. Phần thuế: câu hỏi lại dựng theo mẫu. |

- **Kết luận:**
  - Tỉ lệ đạt vẫn 1/8. Các lỗi hiển thị đã sửa không còn xuất hiện.
  - 022 và 027 đã chuyển từ hỏi lại sang trả lời, nhưng còn thiếu đúng yếu tố mà `check` yêu cầu phân biệt.
  - Lỗi còn lại chủ yếu là nội dung (truy hồi, thiếu yếu tố cần phân biệt) và câu hỏi lại dựng theo mẫu (`grounded_question`, 002 và 048).
