# Kế hoạch xử lý kết luận thuế chung chung — 28/10/2026

Trạng thái: **đã triển khai và kiểm chứng một chuỗi live**. Xem [kết quả, chi phí và giới hạn](PRODUCT_TAX_APPLICABILITY_COMPLETION_20261028.md). Nội dung dưới giữ kế hoạch làm căn cứ đối chiếu.

## Mục tiêu

Khi người dùng hỏi mức thuế/nghĩa vụ của một sản phẩm hoặc trường hợp cụ thể, chatbot phải xác định được điều kiện áp dụng từ dữ kiện có nguồn; nếu còn thiếu dữ kiện quyết định thì hỏi đúng dữ kiện. Một phát biểu đúng về nguyên tắc nhưng chưa giải quyết trường hợp cụ thể không đủ để đánh dấu công việc đã hoàn tất.

Cơ chế áp dụng chung cho các request unit của chatbot, trước hết kiểm chứng trên câu nối tiếp về Trà xanh nhập khẩu. Dùng lại request profiles, conversation task frames, missing_field, applicability guard và support checker đang có.

## Bằng chứng hiện có

Lượt `TASK_CONTEXT_SINGLE_SCHEMA_FIX_RERUN_20261028.json`:

- Nhớ đúng sản phẩm, rewrite đúng câu hỏi GTGT trà xanh nhập khẩu; lỗi strict JSON đã hết.
- JEV nhận diện product_form là field có khả năng liên quan nhưng không yêu cầu làm rõ.
- Generator đưa mức 10% có điều kiện và thêm công thức ngoài đầu ra rate đang hỏi.
- Support checker chấp nhận câu điều kiện, báo unresolved_conditions rỗng, rồi request coverage đánh answered.
- Caveat nhầm phạm vi giữa không chịu thuế và mức 0%; đoạn nguồn về chính sách giảm thuế đã có trong context nhưng chưa được xử lý rõ trong kết luận.

Đối chiếu code:

- `domain/request_profiles.py`, `answer_with_citation.v15.md` cho phép kết luận kèm điều kiện hoặc hỏi lại, chưa phân biệt đủ rõ nhu cầu giải thích nguyên tắc với yêu cầu chốt một trường hợp.
- `domain/applicability.py` hiện chủ yếu kiểm tra loại chủ thể, mục đích sử dụng tài sản và hạch toán đơn vị; chưa có hợp đồng chung để đối chiếu đủ các dữ kiện quyết định cho từng unit.
- `citation_support.v15.md` và `workflows/unit_support.py` đã có unresolved_conditions; cần nâng tiêu chí và hợp đồng kết quả, không thêm một judge độc lập chỉ để hỏi lại cùng việc.
- Task frame đã giữ sản phẩm, yêu cầu gốc và pending_field. Dùng cơ chế này cho câu trả lời bổ sung và sửa dữ kiện.

Các yếu tố trên giải thích đường lọt lỗi quan sát được; không suy ra mọi câu có điều kiện đều sai hoặc mọi sản phẩm đều bắt buộc hỏi thành phần.

## Trình tự triển khai

### 1. Đóng băng lỗi và tiêu chí đầu ra

Giữ nguyên paid artifact. Lấy request, facts/ERP snapshot, các chunk theo ID/hash và đáp án đã lọt thành fixture local có thể replay.

Định nghĩa mục đích áp dụng cho từng unit trong bước rewrite hiện có:

- `general_rule`: hỏi quy định, các trường hợp, mức luật định hoặc công thức chung.
- `apply_to_case`: muốn xác định mức, nghĩa vụ hoặc số tiền cho tình huống/sản phẩm đang nói tới.

Đây là mục đích sử dụng câu trả lời, bổ sung cho kind rate/formula/eligibility/... hiện có. Không thay bộ phân loại đã hoàn thiện. Giữ provenance của câu gốc, kể cả khi lượt hiện tại chỉ là “Thế còn nhập khẩu?”.

Chốt oracle: cùng một câu “mức X nếu...” có thể hữu ích cho general_rule nhưng chưa đủ cho apply_to_case nếu điều kiện quyết định vẫn chưa được xác định.

### 2. Chuẩn hóa quyết định đủ dữ kiện cho từng unit

Mở rộng hợp đồng sinh/kiểm tra hiện có để trả về tình trạng áp dụng: resolved, missing_facts, source_missing, hoặc not_required cho câu hỏi nguyên tắc. Tên field và enum cụ thể chốt khi triển khai schema.

Mỗi dữ kiện được coi là quyết định phải có:

- Điều kiện/nhánh pháp luật liên quan, tham chiếu nguồn và quote có thể kiểm tra.
- Dữ kiện đã biết cùng nguồn USER hoặc ERP thích hợp; không biến metadata ERP thành quote USER hoặc căn cứ thuế suất.
- Dữ kiện còn thiếu thực sự có thể làm đổi kết luận, ánh xạ vào missing_field được hỗ trợ.

Quy tắc chuyển trạng thái:

- Đủ nguồn và đủ dữ kiện: kết luận theo trường hợp, có lý do và trích dẫn.
- Đủ nguồn nhưng còn dữ kiện quyết định: needs_clarification, hỏi một câu có giá trị phân biệt cao nhất.
- Chưa đủ nguồn: dùng cơ chế retrieval repair có giới hạn đang có; nếu vẫn thiếu thì insufficient_evidence hoặc trả phần đã có căn cứ theo hợp đồng hiện tại.
- Câu hỏi nguyên tắc/công thức: trả lời được phần nguyên tắc mà không ép người dùng cung cấp mọi thông tin để tính một trường hợp cụ thể.

Không hardcode sản phẩm “Trà xanh” thành một mức thuế hoặc mặc định thiếu product_form cho mọi câu hỏi về hàng hóa. Chỉ yêu cầu thông tin khi có lý do từ quy định áp dụng. Giữ riêng trạng thái dữ kiện giả định, chưa biết và đã xác nhận.

### 3. Siết bộ kiểm tra và phạm vi truy xuất

Dùng chính support/coverage call hiện có để kiểm tra đồng thời:

1. Quote hỗ trợ nhận định hay không.
2. Điều kiện đó đã được xác định cho trường hợp người dùng hỏi hay chưa.
3. Đã xử lý quy định hiệu lực/giảm thuế có ảnh hưởng đến kết luận hay chưa.

Backend kiểm tra tính nhất quán giữa verdict áp dụng, missing facts, trích dẫn và trạng thái công việc. `supported=true` riêng lẻ không đủ để một unit apply_to_case được đánh answered. Caveat không thể biến dữ kiện chưa biết thành đã xác nhận.

Kiểm tra riêng ý nghĩa của không chịu thuế, thuế suất 0%, miễn thuế và không phải kê khai/tính nộp; mỗi khái niệm phải có căn cứ tương ứng. Phát hiện việc viện dẫn một nhóm mức để chứng minh nhóm khác. Phần được trừ/bỏ sau kiểm tra cũng phải cập nhật lại coverage và certificate hiện có.

Ưu tiên dùng các nguồn đã có trong context. Chỉ truy xuất bổ sung khi thiếu nhánh phân loại, quy định được viện dẫn hoặc chính sách có liên quan. Trước khi kết luận cần thêm data, đối chiếu DB và nguồn chính thức để xác nhận khoảng thiếu; không tăng top_k hoặc nạp lại corpus như một biện pháp mặc định.

### 4. Hoàn thiện lượt hỏi làm rõ và câu trả lời tiếp

Ví dụ UX kỳ vọng khi thiếu dạng hàng:

> “Để xác định thuế GTGT ở khâu nhập khẩu, anh cho biết đây là trà dạng lá/nguyên liệu đã qua những bước sơ chế nào, hay đồ uống trà đã pha chế? Anh có thể gửi mô tả hoặc thành phần trên nhãn.”

Đây là mẫu hành vi, không phải đáp án cố định cho mọi sản phẩm. Tránh mặc định đóng gói hoặc sấy khô luôn đồng nghĩa chế biến thành một sản phẩm khác.

Lượt bổ sung phải cập nhật đúng tác vụ/sản phẩm và tiếp tục yêu cầu gốc. Không hỏi lại field đã được xác nhận hợp lệ, nhưng vẫn hỏi field quyết định khác nếu thực sự còn thiếu. Khi người dùng sửa loại hàng hoặc đổi sản phẩm, điều kiện cũ phải được đánh giá lại.

Khi đã đủ dữ kiện, đầu ra ưu tiên: kết luận → lý do đối chiếu → căn cứ đang áp dụng → thông tin cần thực hiện nếu được hỏi. Câu chỉ hỏi mức thuế không tự mở rộng sang công thức hoặc thủ tục độc lập.

### 5. Kiểm chứng theo cổng chất lượng và ghi trace

Local trước, không gọi provider:

| Nhóm kiểm thử | Kết quả cần đạt |
|---|---|
| Chỉ có tên sản phẩm, còn điều kiện pháp lý quyết định | Hỏi đúng dữ kiện; không chốt mức mặc định |
| Đã đủ dữ kiện phân loại và nguồn | Trả lời cụ thể, không hỏi thêm vô ích |
| Hỏi nguyên tắc/bảng mức/công thức | Trả lời được phần được hỏi, không ép thành tư vấn một ca cụ thể |
| Checker chỉ nhận định câu điều kiện đúng nguồn | Unit apply_to_case chưa được coi hoàn tất nếu thiếu dữ kiện quyết định |
| Có quy định giảm thuế liên quan trong nguồn | Đánh giá ảnh hưởng, hoặc chỉ rõ dữ kiện/nguồn còn thiếu |
| Dẫn nhầm khái niệm hoặc điều khoản | Bị bộ kiểm tra từ chối hoặc sửa theo ngân sách retry hiện có |
| Nhiều lượt làm rõ, sửa dữ kiện, đổi sản phẩm | Giữ đúng tác vụ, không lặp câu hỏi hoặc mang nhầm thuộc tính |
| TNDN 2,5 tỷ/30 tỷ, công thức, thủ tục, câu ngoài phạm vi | Không bị kéo vào hỏi product_form hoặc làm hỏng loại yêu cầu đã có |

Tạo một nhóm kiểm thử với cách diễn đạt khác fixture sửa lỗi; không đánh giá khả năng khái quát chỉ bằng đúng câu đã dùng để sửa. Fake gateway chỉ chứng minh hợp đồng/luồng, không dùng làm số đo chất lượng mô hình.

Khi local đạt, đề xuất một phiên live nhỏ 2–3 lượt: câu đang thiếu dữ kiện → bổ sung dữ kiện → kiểm tra kết luận. Nếu lượt đầu không đạt, dừng, đọc trace và sửa trước khi chạy tiếp. Chi phí thực tế ghi theo từng lượt; không tự chạy lại 10/50 câu.

Mốc hoàn tất: ca thiếu dữ kiện đi đúng nhánh hỏi làm rõ; ca đủ dữ kiện trả đúng kết luận có nguồn; ca hỏi nguyên tắc không bị hỏi lại vô ích; bộ hồi quy đạt; có trace live đối chứng cho hành vi mới. Sau đó mới mở rộng đánh giá sang nhóm hàng khác và chỉ báo cáo phạm vi đã kiểm chứng.

## Chẩn đoán độ trễ đi kèm

Lượt trước ghi khoảng 310 giây trong khi node timings khoảng 28 giây. Bổ sung mốc request nhận vào, đọc history/ERP, graph bắt đầu/kết thúc, lưu DB và trả HTTP để tìm khoảng chưa được đo. Kiểm tra event loop, timeout và khả năng gián đoạn máy nếu bằng chứng cho thấy liên quan. Phân tích bằng log/local trước; không tăng deadline hoặc quy lỗi cho BGE/LLM khi chưa xác định nguyên nhân.

## Phạm vi và chi phí

- Sửa AI_service trên nhánh hiện tại; base Java nằm ngoài phạm vi.
- Phát triển và replay local trước. Kế hoạch không yêu cầu thêm một lượt model vào mọi câu chat; tái sử dụng rewrite, generation, support và JEV hiện có.
- Các thay đổi schema/prompt được version hóa; giữ artifact cũ và cho phép chuyển lại cấu hình trước khi đánh giá đối chứng.
- Chưa thực hiện thay đổi code hay chạy API trả phí trong lượt lập kế hoạch này.
