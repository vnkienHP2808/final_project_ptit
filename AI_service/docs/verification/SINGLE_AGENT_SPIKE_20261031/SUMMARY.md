# Spike: một model nghiên cứu và trả lời, code kiểm tra (31/10/2026)

**Đây là code thử, dùng xong bỏ, không phải code sản phẩm.** Script: `spike_single_agent.py` (bản sao trong thư mục này).

## Cách làm
- Một model trả lời (`openai/gpt-6-luna`) xử lý trọn trong một mạch: liệt kê các trường hợp nguồn phân biệt, tự đề nghị tối đa 2 truy vấn mỗi lượt, tối đa 2 lượt tìm, rồi viết các statement có trích [C#][Q#].
- Code kiểm tra hai điều: [C#][Q#] có thật, câu luật do code chèn nguyên văn; mọi số tiền trong statement phải có trong câu hỏi hoặc trong câu nguồn được trích. Statement không đạt thì bị bỏ. Không có checker LLM nào có quyền xóa.
- Ngữ cảnh ban đầu lấy theo các unit đã cố định từ lần chạy g23, giống chẩn đoán truy hồi. Vì vậy chi phí và thời gian ở đây chưa gồm bước rewrite (khoảng 3–7 giây).
- Ngân sách: `max_context_tokens` + 3.000 token cho các đoạn tìm thêm.

## Kết quả (em chấm sơ bộ theo cột `check`, người dùng cần chấm lại)

| Câu | Lượt gọi | Thời gian | USD | Chấm sơ bộ | Ghi chú |
|---|---|---|---|---|---|
| 002 | 2 | 22,4 s | 0,0044 | Đạt | Thuế suất theo từng loại hàng; hóa đơn điều chỉnh/thay thế kèm văn bản thỏa thuận; điều chỉnh thuế đầu vào. Truy hồi gốc lần này có 91/2026 Điều 10. |
| 008 | 2 | 23,5 s | 0,0042 | Đạt | Thuế đầu vào của hàng tổn thất không được bồi thường vẫn được khấu trừ nếu có hồ sơ chứng minh. Chi phí hủy hàng được trừ khi tính TNDN. Chưa có danh mục hồ sơ chi tiết. |
| 022 | 3 | 31,6 s | 0,0078 | Đạt | Phân biệt sai mã số thuế/tên hàng (điều chỉnh hoặc thay thế, văn bản thỏa thuận) với các sai sót khác; nêu kỳ kê khai khi nhận hóa đơn điều chỉnh. |
| 027 | 3 | 35,1 s | 0,0074 | Sai | Chưa phân biệt rõ khuyến mại với quà tặng về chi phí được trừ. Có các statement thừa về thanh toán từ 5 triệu đồng. |
| 039 | 3 | 43,5 s | 0,0082 | Đạt | Phạm vi thuế nhà thầu, tỉ lệ TNDN 5% cho dịch vụ, GTGT của phần mềm, nhánh nền tảng thương mại điện tử, hạch toán. Hỏi lại kênh mua. |
| 043 | 2 | 21,5 s | 0,0049 | Sai | Có bảng kê 02/TNDN cho người sản xuất trực tiếp. Chưa nói trường hợp người mua đi bán lại, chưa tách hồ sơ thuế với yêu cầu nguồn gốc chuyên ngành. |
| 047 | 3 | 36,6 s | 0,0075 | Sai | Có đối chiếu POS, hóa đơn, ngân hàng; tách doanh thu với thu hộ và thuế gián thu. Thiếu đổi trả, hủy, chiết khấu. |
| 048 | 2 | 34,1 s | 0,0055 | Đạt | Phân biệt địa điểm kinh doanh với chi nhánh; đăng ký thuế liên thông; mã số địa điểm không phải mã số thuế. Hỏi lại cùng tỉnh hay khác tỉnh. |

- **Sơ bộ 5/8 đạt.** Cùng nhóm câu, luồng hiện tại có lập kế hoạch được 0/7 (048 chưa chạy); trước khi có kế hoạch là 1/8.
- **Chi phí trung bình 0,0062 USD/câu**, so với 0,0126 (có lập kế hoạch) và 0,0077 (trước khi có kế hoạch). Con số này chưa gồm bước rewrite.
- **Thời gian 21–44 giây**, cộng 3–7 giây rewrite. 039 sát hạn 55 giây.
- **Chi phí spike: khoảng 0,058 USD.** Gồm: lần đầu Docker tắt 0,0004; hai lượt nền hỏng vì script không bắt `IncompleteLegalContext`, mỗi lượt mất khoảng 0,004 cho lần gọi model đầu tiên; các lượt chạy thành công 0,0498.

## Giới hạn của spike
- Mỗi câu chỉ chạy một lần, chưa đo độ dao động. Câu 002 đạt nhờ truy hồi gốc lần này có đúng đoạn.
- Không có checker LLM kiểm tra nội dung: một statement có thể đọc sai câu nguồn mà vẫn qua, vì code chỉ kiểm trích dẫn và số tiền.
- Chưa có hội thoại nhiều lượt, các lựa chọn khi hỏi lại, hay hợp đồng `per_part` và `case_resolution` mà FE/BE đang dùng.
- Người chấm là em, chỉ sơ bộ.

## Phép đo tách biến: luồng hiện tại, checker chỉ gắn cờ (31/10)

- **Cách đo.** `scripts/diagnose_stage_answer.py --checker-flag-only`, kết quả ở `docs/verification/STAGE_DIAG_20261030/answer_checker_flag_only/`. Luồng hiện tại giữ nguyên (lập kế hoạch bật, cùng các model đo). Checker vẫn chạy và vẫn tính tiền, nhưng phán định của nó không làm thay đổi câu trả lời. Việc checker lẽ ra sẽ làm được ghi vào trace `ablation_checker_flags`. Chi phí 0,0979 USD.

| Câu | Luồng hiện tại | Chỉ bỏ quyền xóa của checker | Spike một model |
|---|---|---|---|
| 002 | Sai | Đạt | Đạt |
| 008 | Sai (từ chối) | Sai: chỉ có VAT, không có TNDN | Đạt |
| 022 | Sai | Sai: quá hạn 55 s (3 lượt trả lời + checker) | Đạt |
| 027 | Có thể đạt | Có thể đạt | Sai |
| 039 | Sai | Sai: chỉ có phạm vi VAT | Đạt |
| 043 | Sai | Sai | Sai |
| 047 | Sai | Sai: chỉ có đối chiếu ngân hàng | Sai |
| 048 | (chưa chạy) | Sai: khẳng định cửa hàng khác tỉnh phải khai phân bổ, checker đã gắn cờ câu này | Đạt |

- **Kết luận.** Chỉ bỏ quyền xóa của checker cho khoảng 1–2/8 câu đạt; spike một model cho 5/8. Phần cải thiện chủ yếu đến từ việc một model làm trọn: model của luồng hiện tại trả lời thiếu ngay từ đầu ở 008, 039, 043, 047.
- **Checker vẫn có giá trị.** Có 4 lần checker gắn cờ. Với 048 (khẳng định nghĩa vụ phân bổ) và 027 (gán câu "cho, biếu, tặng" thành khuyến mại), cờ nhiều khả năng đúng. Với 002 (câu 2), cờ có vẻ sai. Với 047, đó là yêu cầu tìm thêm nguồn, không phải lỗi nội dung. Nếu bỏ hẳn checker, các lỗi như ở 048 sẽ lọt qua.
- **Chi phí và thời gian.** Luồng hiện tại trung bình 0,0122 USD/câu, 27–55 giây. Spike 0,0062 USD/câu, 21–44 giây (chưa gồm rewrite).

## Spike lần 2: một model, checker chỉ góp ý, model tự sửa một lần (31/10)

- **Cách làm.** `spike_single_agent2.py`, kết quả ở `run2_with_checker/`. Như spike lần 1, thêm một bước: checker (`deepseek/deepseek-v4.1-flash`) kiểm từng statement với đúng câu nguồn được trích. Statement nào bị gắn cờ được gửi lại cho chính model trả lời kèm lý do; model tự quyết sửa, bỏ hay giữ. Mỗi câu chỉ sửa một lần. Checker không xóa gì.
- **Bộ câu.** 8 câu đang sai, cộng 8 câu luồng cũ làm đúng ở lần đo 50 câu (003, 006, 009, 011, 013, 019, 033, 049), để kiểm xem có làm hỏng câu đang đúng không. Ngữ cảnh ban đầu lấy theo các unit đã cố định từ lần chạy trước.
- **Chi phí** 0,1055 USD, trung bình 0,0066 USD mỗi câu (chưa gồm rewrite).

| Câu | Chấm sơ bộ | Thời gian | Ghi chú |
|---|---|---|---|
| 002 | Đạt | 25,2 s | |
| 008 | Đạt | 18,6 s | VAT không phải điều chỉnh nếu có hồ sơ tổn thất; TNDN chi phí hủy hàng được trừ |
| 022 | Đạt | 16,8 s | |
| 027 | Đạt | 36,6 s | Lần này tách khuyến mại (giá tính thuế bằng 0) với biếu, tặng (giá thị trường). Ở lần 1 câu này sai. |
| 039 | Đạt, sát ngưỡng | 47,1 s | Checker gắn cờ một câu về loại trừ; model đã sửa. Thiếu tỉ lệ 5% so với lần 1. |
| 043 | Chờ người dùng chấm | 30,6 s | Có tách người sản xuất trực tiếp với người bán khác, hồ sơ thuế với yêu cầu nguồn gốc, nhưng diễn đạt rối |
| 047 | Sai | 35,5 s | Có tách doanh thu với dòng tiền (thời điểm lập hóa đơn); vẫn thiếu đổi trả, hủy, chiết khấu |
| 048 | Đạt | 43,9 s | Lần này không khẳng định sai nghĩa vụ phân bổ |
| 003 | Đạt | 46,4 s | Checker gắn cờ một câu; model giữ vì câu nguồn đúng là nói vậy |
| 006 | Đạt | 39,7 s | |
| 009 | Đạt | 7,4 s | |
| 011 | Đạt | 19,9 s | Hạn mức 1,6 tỷ; hỏi giá đã gồm thuế chưa |
| 013 | Đạt | 21,9 s | |
| 019 | Nội dung đạt, **quá hạn** | 56,3 s | Vượt hạn 55 giây ngay cả khi chưa tính rewrite, nên trong sản phẩm câu này sẽ bị cắt |
| 033 | Đạt | 11,1 s | |
| 049 | Chờ người dùng chấm | 22,4 s | Luồng cũ từ chối và được chấm đúng. Lần này nêu định nghĩa địa điểm kinh doanh dạng điều kiện "Nếu…" và ghi rõ nguồn chưa có quy định riêng cho kho chỉ chứa hàng. |

- **Tổng sơ bộ:** 12/16 đạt chắc chắn (6/8 câu đang sai, 6/8 câu đang đúng), 2 câu chờ chấm (043, 049), 1 câu sai (047), 1 câu quá hạn (019).
- **Checker góp ý:** gắn cờ ở 6 câu. Model sửa ở 039. Ở 003 và 006, model giữ nguyên vì câu nguồn đúng là nói vậy, tức checker gắn cờ sai mà không xóa được câu đúng. Ở 019, model giữ một câu bị gắn cờ, cần người chấm xem lại.
- **Rủi ro lớn nhất là thời gian.** 039, 003, 048 mất 44–47 giây; cộng 3–7 giây rewrite là sát hạn 55 giây. 019 đã vượt hạn. Một lượt tìm thêm cộng một lượt sửa có thể đẩy thời gian qua hạn.

## Spike 2 trên đủ 50 câu (31/10/2026)

### Thiết lập
- **Cách chạy.** Cùng cách với spike 2: một model trả lời (gpt-6-luna), checker DeepSeek chỉ góp ý, model sửa tối đa một lần, code kiểm [C#][Q#] và số tiền.
- **Script.** `spike_full50.py` là bản chép của `spike_single_agent2.py`, chỉ đổi phần khung chạy. Câu lỗi vẫn ghi lại và chạy tiếp; câu đã có kết quả thì bỏ qua.
- **Bước rewrite.**
  - 47 câu dùng các phần câu hỏi (unit) đã tách sẵn từ lần chạy trước, nên không tính thời gian rewrite (khoảng 3–7 s mỗi câu).
  - 3 câu chưa có unit (001, 014, 029) chạy classify và rewrite thật; chi phí và thời gian của hai bước này được tính.
- **Kết quả** nằm trong `full50/`.
- **Chi phí: 0,2946 USD**, trung bình 0,0059 USD mỗi câu. Lần chạy đầu dừng ở 029 vì lỗi in kết quả trong script; kết quả 029 đã lưu nên không phải trả lại.
- **Độ trễ:**
  - trung bình 26,1 s; p90 42,0 s; tối đa 56,9 s;
  - 2 câu trên 45 s; 1 câu trên hạn 55 s (050).

### Tổng hợp (người vận hành chấm sơ bộ, tiêu chí nhị phân như mốc 30/10)
| Chỉ số | Spike 2 | Mốc 30/10 (luồng hiện tại) |
|---|---|---|
| Đúng | **38** | 14 |
| Chưa chắc, chờ người dùng chấm | 3 (032, 036, 049) | — |
| Sai (gồm đúng một phần, lỗi, quá hạn) | 9 | 36 |
| **Tỉ lệ đúng** | **76%** (từ 76% đến 82% tùy 3 câu chờ chấm) | 28% |
| Chi phí trung bình mỗi câu | 0,0059 USD (chưa gồm rewrite ở 47 câu) | 0,0049 USD |
| Độ trễ trung bình / tối đa | 26,1 s / 56,9 s (chưa gồm rewrite ở 47 câu) | 19,2 s / 49,8 s |

### Theo nhóm thuế (nhóm đầu tiên của câu; số câu đạt / chờ chấm / sai)
| Nhóm | Đạt | Chờ chấm | Sai |
|---|---|---|---|
| GTGT | 13 | 0 | 0 |
| Hóa đơn | 10 | 0 | 1 |
| Kế toán | 1 | 0 | 2 |
| TNDN | 5 | 0 | 4 |
| Quản lý thuế | 1 | 2 | 1 |
| TNCN | 4 | 1 | 1 |
| Nhà thầu nước ngoài | 4 | 0 | 0 |

### Câu sai và câu chờ chấm
| Câu | Kết quả | Lý do |
|---|---|---|
| 021 | sai | Không xử lý chứng từ đã lập tại quầy; mốc cũ cũng thiếu đúng ý này. |
| 023 | sai | Không tách hồ sơ bắt buộc với hồ sơ hỗ trợ; mốc cũ cũng thiếu ý này. |
| 025 | sai | Chỉ dẫn tổn thất do thiên tai, bất khả kháng; không dùng quy tắc tổn thất, hao hụt của TT 20/2026. |
| 029 | sai | Bước rewrite lỗi, giống mốc cũ. Đây là lỗi của bước rewrite có sẵn, không phải của cách một model. |
| 031 | sai | Không phân biệt "không có hóa đơn GTGT" với "không có hóa đơn hợp pháp" (hộ kinh doanh vẫn có hóa đơn bán hàng). |
| 037 | sai | Thiếu phần quyết toán và ủy quyền khi có nhiều nguồn thu nhập. |
| 043 | sai | Đảo nhánh: bảng kê 02/TNDN là hồ sơ cho người sản xuất trực tiếp bán ra, nhưng câu trả lời lại nói nguồn không có hồ sơ cho nhánh này. |
| 047 | sai | Không nói đến trạng thái giao dịch, đổi trả, chiết khấu; không tách doanh thu với dòng tiền. |
| 050 | sai | Nội dung đúng nhưng 56,9 s, quá hạn 55 s. |
| 032 | chờ chấm | Hỏi "hạch toán tập trung hay độc lập" dù người dùng nói chi nhánh phụ thuộc. Có câu "không liệt kê bán lẻ" cần xem lại. |
| 036 | chờ chấm | Tiền đồng phục chỉ xét dạng khoán; nói nguồn thiếu quy định về đồng phục cấp bằng hiện vật. |
| 049 | chờ chấm | Trả lời có điều kiện; nói rõ thiếu quy tắc cho kho chỉ để chứa hàng. Mốc cũ từ chối và được chấm đúng. |

### Lưu ý
- **Người chấm là người vận hành, chấm sơ bộ.** Người dùng cần chấm lại, nhất là các câu "đạt" mà mốc cũ chấm đúng một phần: 004, 005, 016, 017, 026, 030, 035, 038, 041, 042.
- **So sánh chưa hoàn toàn công bằng.** 47/50 câu bỏ qua bước rewrite (dùng lại unit đã tách) và không đi qua BE.
- **Chưa đo hội thoại nhiều lượt** và chưa đo tính thuế TNDN (task 2).
- **Không thấy số tiền hay thuế suất bịa.** Code đã chặn mọi số tiền không có trong câu hỏi hoặc câu trích dẫn.
