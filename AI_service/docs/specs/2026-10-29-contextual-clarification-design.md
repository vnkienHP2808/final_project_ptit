# Spec: Hỏi lại theo ngữ cảnh thay cho câu mẫu viết cứng

Ngày: 29/10/2026 · Trạng thái: người dùng duyệt hướng 29/10, chờ phiên sở hữu `tax_qa/**` lập plan · Phạm vi code: `AI_service/app/modules/tax_qa/**` (vùng file của phiên "ai-service-rag-implementation")

## 1. Vấn đề

Câu hỏi lại hiển thị cho người dùng là câu mẫu viết cứng. `domain/clarification.py:107` có `QUESTIONS`, 22 câu gắn theo nhãn trường: `tax_method`, `product`, `purpose`, `details`, ... Model chỉ chọn nhãn, rồi `clarification_for()` trả câu mẫu tương ứng. Khi model chọn nhãn chưa sát thì câu hỏi lạc đề.

Thử nghiệm ngày 29/10 (`docs/verification/MODEL_COMPARE_20261029/SUMMARY.md`) cho thấy:
- retail_038 hỏi về ủy quyền quyết toán TNCN nhưng nhận được câu "phương pháp tính thuế nào?". Lỗi này xảy ra với cả GPT-4.1 lẫn Luna.
- retail_001, 019 và 024 bị lạc đề với Luna.
- retail_039 nhận câu hỏi chung "Khoản tiền hoặc giao dịch đang hỏi thuộc loại nào?".

Ngoài ra, câu mẫu đang dùng luôn làm **trạng thái hội thoại**. `domain/query.py` (dòng 43, 64, 99) và `domain/conversation_memory.py:40` tìm nguyên văn câu mẫu trong lịch sử để biết hệ thống đang chờ người dùng trả lời trường nào.

## 2. Nguyên tắc (cách Claude và các trợ lý hiện nay hỏi lại)

1. Chỉ hỏi khi câu trả lời thật sự đổi theo dữ kiện đó.
2. Câu hỏi viết riêng cho tình huống của người dùng, nhắc lại đúng điều họ hỏi.
3. Nói vì sao cần biết, kèm các lựa chọn cụ thể lấy từ điều luật.
4. Trả lời trước phần trả lời được, theo từng nhánh có điều kiện, rồi mới hỏi để chọn nhánh.
5. Mỗi lần chỉ hỏi điều quyết định nhất, và không hỏi lại điều người dùng đã nói.
6. Được giả định hợp lý khi rủi ro thấp, miễn là nói rõ giả định đó.

## 3. Thiết kế

### 3.1 Hỏi hay không (nguyên tắc 1)
- Chỉ hỏi khi có ít nhất hai nhánh luật cho **kết quả khác nhau**, ví dụ thuế suất khác, nghĩa vụ khác hoặc thủ tục khác. Mỗi nhánh có trích dẫn.
- Nếu mọi nhánh cho cùng kết quả thì trả lời luôn, không hỏi.
- Logic này đã có một phần ở `justified_field(... branches, conclusion_changes)`. Mở rộng nó cho đường `case_resolution` / `derive_decision`.

### 3.2 Giả định có nói rõ (nguyên tắc 6)
- Chỉ được giả định từ dữ liệu có cấu trúc đang có, như `company_context` (doanh nghiệp, siêu thị bán lẻ) hoặc hồ sơ ERP. **Không bao giờ giả định số liệu, kỳ tính thuế hay điều kiện ưu đãi/loại trừ.**
- Giả định phải nằm trong câu trả lời dưới dạng một statement riêng, ví dụ: "Em hiểu đây là doanh nghiệp kinh doanh siêu thị; nếu không đúng anh/chị cho em biết."

### 3.3 Trả lời theo nhánh (nguyên tắc 4)

Quy tắc cũ cần đổi: `derive_decision` (`workflows/case_resolution.py:161`) đang đặt `statements=[]` mỗi khi còn condition `unknown`.

Quy tắc mới khi còn đúng một condition quyết định ở trạng thái unknown:
- Cho phép tối đa N statement **có điều kiện** (đề xuất N = 3). Mỗi statement:
  - mở đầu bằng điều kiện, dạng "Nếu …";
  - gắn với đúng một nhánh và có trích dẫn đoạn luật nêu điều kiện đó.
- Không được có statement kết luận vô điều kiện cho câu hỏi chính.
- Backend kiểm tra:
  - mỗi statement có điều kiện phải có nguồn, và tham chiếu được tới một nhánh đã khai;
  - không statement nào khẳng định nhánh đúng.
  Vi phạm thì quay về hành vi cũ, tức chỉ hỏi.
- Số liệu (ví dụ "500 triệu × 15%") chỉ được tính khi mọi dữ kiện số đã biết. Calculator TNDN vẫn là nguồn của con số.

### 3.4 Câu hỏi (nguyên tắc 2, 3, 5)
- Model trả về câu hỏi dạng có cấu trúc, thay cho việc chỉ chọn nhãn:

  ```
  clarification: {
    field,
    question,
    why,
    options: [{label, consequence, citation}],
    asked_about_quote
  }
  ```

  Trong đó:
  - `field`: nhãn máy, giữ nguyên enum hiện có, dùng làm trạng thái;
  - `question`: câu hỏi viết riêng cho tình huống;
  - `why`: vì sao cần biết;
  - `options`: các lựa chọn, mỗi lựa chọn có hệ quả và nguồn;
  - `asked_about_quote`: đoạn nguyên văn trong câu hỏi của người dùng mà câu hỏi lại nhắm vào.
- Backend kiểm bằng code, không gọi model:
  - `asked_about_quote` là chuỗi con của câu hỏi hiện tại;
  - mỗi `option.citation` trỏ tới đoạn luật có trong ngữ cảnh, và đoạn đó chứa điều kiện nhánh;
  - `field` chưa có fact `known` trong bộ nhớ hội thoại, tức không hỏi lại điều đã có;
  - có ít nhất 2 option với `consequence` khác nhau.
  Không đạt thì sửa schema một lần. Vẫn không đạt thì dùng câu mẫu `QUESTIONS[field]`, xem 3.6.
- Chọn trường để hỏi: khi có nhiều condition unknown, hỏi trường loại được nhiều nhánh nhất. Hòa thì lấy trường xuất hiện đầu tiên trong `MISSING_ORDER` của loại thuế, hoặc thứ tự condition.
- Hiển thị cho người dùng, gồm:
  - câu hỏi;
  - một dòng "vì sao";
  - danh sách lựa chọn, mỗi lựa chọn kèm hệ quả và trích dẫn.

### 3.5 Trạng thái hội thoại
- Lưu `pending_field` có cấu trúc trong kết quả và bộ nhớ hội thoại; chỗ này đã có, cần dùng nhất quán.
- Lưu thêm `pending_options`, gồm các nhãn lựa chọn, để lượt sau hiểu được câu trả lời ngắn kiểu "loại thứ hai" hay "đã sao vò".
- **Bỏ mọi chỗ so khớp nguyên văn câu mẫu trong lịch sử:** `query.py` dòng 43, 64, 99 và `conversation_memory.py:40`.
- Dữ liệu cũ đã lưu, tức các phiên chỉ có câu mẫu mà không có `pending_field`, vẫn đọc được qua một nhánh tương thích có test.

### 3.6 Câu mẫu chỉ còn là dự phòng
- Giữ `QUESTIONS` chỉ để dùng khi câu hỏi do model viết không qua bước kiểm.
- Ghi trace `clarification_fallback_template` kèm `field`, và đếm số lần dùng trong báo cáo đánh giá.
- Mục tiêu: tỉ lệ dùng câu mẫu dưới 20% các lượt hỏi lại trên bộ đo. Vượt ngưỡng thì sửa prompt hoặc schema, không coi là bình thường.

## 4. Tiêu chí đạt
1. retail_001, 019, 024, 038 và 039 (SELECTION 29/10) hỏi lại đúng trọng tâm:
   - nhắc tới đúng điều người dùng hỏi;
   - với 001, nêu được hai nhánh sơ chế / chế biến kèm hệ quả thuế suất và nguồn.
2. Các câu vốn hỏi lại đúng vẫn đúng: CIT turn 1 hỏi thu nhập tính thuế, retail_035, retail_050.
3. Không tăng số lượt trả lời có kết luận vô điều kiện khi còn thiếu dữ kiện. Kiểm bằng test hiện có của `derive_decision` cùng test mới cho statement có điều kiện.
4. Toàn bộ `tests/unit` xanh, có test cho từng bước kiểm ở 3.4 và nhánh tương thích ở 3.5.
5. Tỉ lệ dùng câu mẫu dự phòng được báo cáo.

## 5. Đo
- Cấu hình: `MODEL_ANSWER=openai/gpt-6-luna`, `MODEL_VERIFY=deepseek/deepseek-v4.1-flash`, các model khác giữ như cấu hình chính. Chỉ đặt bằng biến môi trường của tiến trình BE, không sửa `.env`.
- Bộ đo: các lượt ở tiêu chí 1 và 2, cùng kịch bản CIT 2 lượt; chạy trước và sau khi sửa. Chi phí ước tính dưới 0,10 USD mỗi lần. **Không dùng GPT-4.1.**
- Mỗi lần chạy có phí cần người dùng cho phép. Lần này người dùng đã duyệt hướng; trước khi chạy vẫn báo ước tính chi phí.

## 6. Ngoài phạm vi
- FE hiển thị lựa chọn dạng nút bấm (FE chờ design system).
- Đổi enum trường dữ kiện.
- Sửa lỗi schema của checker Gemini (việc riêng của phiên sở hữu, đã có kết quả A/B).

## 7. Rủi ro
- **Statement có điều kiện có thể bị người dùng đọc như kết luận.** Bắt buộc mở đầu bằng "Nếu …" và có câu hỏi chọn nhánh ngay sau.
- **Câu hỏi do model viết có thể vẫn lệch trọng tâm** mà bước kiểm bằng code không bắt được. Bước kiểm chỉ chắc chắn về nguồn và về việc không hỏi lại; độ đúng trọng tâm phải đo bằng mục 5.
- **Câu trả lời dài hơn.** Giới hạn N = 3 nhánh và không quá 2 câu cho mỗi lựa chọn.
