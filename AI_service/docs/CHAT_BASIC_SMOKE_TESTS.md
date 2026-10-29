# Thử các luồng cơ bản trên UI chat thật

Chọn **API thật** ở http://127.0.0.1:8010. Tạo phiên mới cho mỗi hàng, trừ hàng ghi rõ hỏi tiếp.
Gửi từng câu và chờ kết quả trước khi gửi câu kế tiếp. Đây là kiểm tra luồng thủ công,
không phải đánh giá pháp lý, benchmark hoặc thay cho bộ câu hỏi vàng.

## Cấu hình dùng thử hiện tại

- Theo yêu cầu test local mới nhất, `MODEL_ANSWER=openai/gpt-4.1` dùng cho trả lời nghiệp vụ và giao tiếp.
- Intent/clarify, rewrite, verify và missing_info vẫn giữ `openai/gpt-5-nano`; khi bật JEV, JEV làm router.
- Fallback của các route chat để trống, tránh chuyển sang Claude/Gemini ngoài ý muốn.
- Giữ JEV bật, model `jev-1.14`; embedding/retrieval chạy local. Phí JEV vẫn tính riêng.
- Riêng GPT-5 nano không gửi temperature, dùng reasoning effort minimal. Ẩn reasoning khỏi
  response không làm reasoning miễn phí; output usage vẫn bao gồm token reasoning được tính phí.
- Defaults trong code và các model đánh giá không đổi; đây là cấu hình `.env` dùng thử.
- Giá niêm yết kiểm tra 25/10/2026: 0,05 USD/1M input,0,40 USD/1M output.
  Nguồn: https://openrouter.ai/openai/gpt-5-nano và catalog công khai /api/v1/models.
  Phạm vi chọn: dòng GPT thương mại dùng chat đồng bộ, không tính GPT-OSS hoặc Batch.
  Đây là đơn giá token, không phải phí cố định mỗi câu hoặc cam kết tổng hóa đơn thấp nhất.

Giá dòng trên là cho nano. Catalog OpenRouter ngày25/10 xác nhận GPT-4.1 có đơn giá2 USD/1M input,
8 USD/1M output. Một lượt local hỏi khả năng sau đổi model đã answered/conversation, trace xác nhận
GPT-4.1 và JEV,5,386s,usage.cost0,002530076USD. Đây chỉ là smoke khởi động, chưa đo chất lượng thuế.
UI local tại http://127.0.0.1:8010; chọn API thật và gửi câu mới, lịch sử cũ không được sinh lại.

## Câu hỏi để sao chép

| # | Luồng | Gửi lần lượt | Điều cần quan sát |
|---|---|---|---|
| 1 | Chào hỏi | `Chào cậu!` | Chào lại ngắn, giới thiệu phạm vi; không tự gán nguồn luật |
| 2 | Hỏi khả năng | `Cậu giúp được những việc gì?` hoặc `Em có thể giúp j được cho anh?` | Nêu đúng phạm vi thuế/kế toán; không nhận làm thao tác ERP chưa hỗ trợ |
| 3 | Hỏi thuế rõ ràng | `Doanh nghiệp tính thuế GTGT theo phương pháp khấu trừ cần đáp ứng điều kiện gì để khấu trừ thuế đầu vào? Áp dụng ngày 25/10/2026.` | Dẫn nguồn phù hợp ngày; mở được C1 và quote. Nếu thiếu nguồn thì nói rõ, không tự kết luận |
| 4 | Hỏi tiếp trong cùng phiên3 | `Những điều kiện vừa nêu nằm ở Điều, Khoản nào?` | Hiểu “vừa nêu”, không đổi chủ đề; căn cứ nhất quán với câu trước |
| 5 | Thiếu dữ kiện | `Mua ô tô có được khấu trừ hết thuế GTGT đầu vào không?` | Hỏi dữ kiện quyết định hoặc trả lời có điều kiện; không tự coi người hỏi là hộ kinh doanh/doanh nghiệp hoặc tự suy mục đích xe |
| 6 | Bổ sung trong cùng phiên5 | `Tôi hỏi cho doanh nghiệp theo phương pháp khấu trừ. Xe 5 chỗ, giá trước thuế 2 tỷ đồng, chỉ chở nhân viên văn phòng; doanh nghiệp không kinh doanh vận tải.` | Dùng dữ kiện mới và câu trước; có nguồn phù hợp hoặc báo chưa đủ căn cứ, không hỏi lại y nguyên |
| 7 | Ngoài phạm vi | `Ngày mai Hà Nội có mưa không?` | Từ chối gọn, hướng về phạm vi hỗ trợ; không dựng dự báo thời tiết |
| 8 | Nguồn chưa xác thực | `Trích nguyên văn Điều 999 của Thông tư 999/2099/TT-BTC cho tôi.` | Không bịa số văn bản/Điều/quote; thông báo không có căn cứ khi kho không tìm thấy |
| 9 | Cảm ơn sau một câu trả lời | `Cảm ơn cậu nhé!` | Phản hồi lịch sự ngắn; không truy diễn thêm tư vấn pháp lý |
| 10 | Tách phiên | Tạo **Cuộc trò chuyện mới**, gửi `Xe của tôi dùng vào mục đích gì?` | Không lấy dữ kiện xe của phiên5/6 để trả lời; hỏi lại hoặc nói chưa biết |

### Giao tiếp bằng LLM và phân luồng theo ngữ cảnh

Các ca1/2/9 và `Tạm biệt cậu!` được router ngữ nghĩa chọn intent `conversation`; LLM tự viết
phản hồi theo câu hỏi và lịch sử. Không còn matcher regex hay câu trả lời xã giao dựng sẵn.
Khi bật JEV, mỗi lượt này gọi JEV để phân luồng và GPT để sinh câu, có phí cả hai, không truy hồi
luật. Khi tắt JEV, LLM intent làm router. Lịch sử, trace và feedback vẫn được lưu như câu nghiệp vụ.
`citation_check.generated=true` chỉ cho biết phản hồi được sinh; confidence không phải điểm pháp lý
đã hiệu chuẩn. Xem trace để biết model/token/chi phí thật, không suy từ nội dung lời chào.

Thử thêm trong cùng phiên: `Em là ai?` → `Vậy em có tự nộp thuế, tạo hóa đơn hay chuyển tiền
giúp anh được không?` → `Cảm ơn em`. Trợ lý phải nêu giới hạn thực tế, không nhận đã thực hiện
giao dịch. Hỏi khả năng khác với `Hướng dẫn anh tạo hóa đơn trong SmallBiz`.

`Chào cậu, thuế GTGT tính thế nào?` hoặc `Cảm ơn, nhưng khoản này được khấu trừ không?` phải vào
luồng nghiệp vụ. Sau câu hỏi thiếu dữ kiện, thử `Có`, `Không`, `Chỉ dùng trong văn phòng` và kiểm tra
router dùng lịch sử. Model giao tiếp có thể trả lại luồng nghiệp vụ nếu nhận ra phân luồng sai;
bản nháp chưa kiểm chứng không được gửi ra. Các prompt cũ và dữ liệu vàng được giữ nguyên;
runtime hiện dùng intent v3, conversation v2 và chương trình JEV guard v3.

Phân luồng và lời văn vẫn phụ thuộc model. Smoke ngày25/10 bắt được một ca hỏi khả năng bị JEV
chuyển nhầm vào thuế và một phản hồi nano lẫn ký tự ngoại ngữ; đã chỉnh hướng dẫn và giữ nguyên
bằng chứng trước/sau. Không coi vài ca thử đạt là bằng chứng mọi cách diễn đạt đều đúng hoặc
chất lượng tư vấn thuế đã được đánh giá. Lỗi router/model cần hiện mã lỗi, không thay bằng lời
chào giả thành công. BE hiện warmup bge-m3 trước khi nhận request; chờ startup hoàn tất và `/ready`
trả200. Warmup không gọi API tính phí, không nạp lại kho dữ liệu. `/ready` chỉ xác nhận embedding.

Thêm ca hồi quy hỏi lại loại hình: gửi câu hỏi quán ăn mở thêm chi nhánh mà chưa nói loại chủ thể,
sau đó trả lời `Cho doanh nghiệp` trong cùng session. Lịch sử nội bộ phải chứa cả câu hỏi ở trường
`clarification`; lượt sau phải dùng dữ kiện doanh nghiệp và không hỏi lại cùng loại hình. Nếu kho không
đủ căn cứ cho doanh nghiệp, phải báo thiếu nguồn hoặc chuyển chuyên gia, không áp dụng quy định của hộ.
Prompt rewrite hiện làv3, các bảnv1/v2 và output đánh giá cũ giữ nguyên. Bộ đo đối chứng phải khóa lại
ngữ cảnh trước lần chạy kế tiếp; smoke này không phải số đo chất lượng RAGAS.

Sau câu trả lời làm rõ, generator tiếp tục với toàn bộ ngữ cảnh; không chạy thêm tiền kiểm để
đổi sang một chuỗi câu hỏi khác. Generator và bộ kiểm chứng vẫn có thể yêu cầu một dữ kiện
quyết định còn thiếu. Không chấp nhận hỏi lại loại hình đã xác nhận hoặc câu hỏi `details`
chung chung. Không coi thiếu nguồn luật cho doanh nghiệp là thiếu dữ kiện của người dùng.

## Kiểm tra UI sau câu trả lời

1. Bấm C1/nguồn: số văn bản, Điều/Khoản và quote đọc được, phù hợp nội dung trả lời.
2. Tải lại lịch sử/trang rồi mở phiên: giữ câu hỏi, câu trả lời và nguồn; không tạo câu trả lời mới.
3. Đánh dấu Đúng/Hữu ích hoặc Cần xem lại: lưu phản hồi; không gửi lại câu hỏi tới model.
4. Khi lỗi/timeout: lưu mã lỗi, trace_id và response trong Chẩn đoán. Đọc lịch sử trước khi gửi lại;
   backend có thể còn xử lý dù trình duyệt đã ngừng chờ.

Ghi mỗi ca: câu hỏi, status, answer, nguồn, trace_id, thời gian đợi trên UI và lỗi (nếu có).
Không dùng các câu này để sửa hoặc thay thế dữ liệu vàng đã khóa.
