# Spec: Agent khai khía cạnh theo danh mục cố định, code bắt tìm khía cạnh chưa có nguồn

Ngày: 01/11/2026 · Trạng thái: **ĐÃ GỠ 01/11**: đo 5 câu nhóm 0/5 cải thiện (`docs/verification/AGENT_ASPECTS5_20261101/SUMMARY.md`); code đã gỡ theo duyệt của người dùng, chỉ giữ test chặn rò tiêu chí chấm vào prompt · Phạm vi code: `app/modules/tax_qa/workflows/agent_answer.py`, `workflows/nodes/agent.py`, `app/prompts/agent_answer.v1.md`, `agent_revise.v1.md`, `tests/unit/test_agent_answer.py` · Spec nền: `docs/specs/2026-10-31-agent-answer-design.md`

## 1. Vấn đề và căn cứ

Lần đo đủ 50 câu qua BE ngày 31/10 cho kết quả 38/50. Đo lại sau bản sửa tách câu cho 39–40/50. Chẩn đoán (`docs/verification/AGENT_FULL50_20261031/DIAGNOSIS.md`, nhóm 2) và trace đầy đủ của lần đo lại (`docs/verification/AGENT_FIX1_QUOTES_20261031/`) cho thấy 5 câu 008, 021, 022, 037, 047 sai cùng một kiểu. Model dựng danh sách `cases` **từ những gì nguồn đang có**, không từ **những gì người dùng cần làm**. Vì thế khía cạnh nào chưa có đoạn nguồn thì không bao giờ được nghĩ tới hay đi tìm:

| Câu | Khía cạnh bị thiếu | Model đã làm gì |
|---|---|---|
| 008 | chi phí TNDN của hàng tiêu hủy | 3 lượt, mọi `cases` và truy vấn đều về GTGT |
| 021 | xử lý hóa đơn đã lập tại quầy | 0 lượt tìm, `missing` rỗng |
| 022 | điều kiện khấu trừ, kê khai khi hóa đơn sai | tìm kỳ kê khai, không tìm điều kiện khấu trừ |
| 037 | quyết toán, ủy quyền khi có nhiều nơi trả lương | 0 lượt tìm, các `cases` chỉ về người phụ thuộc |
| 047 | đổi trả, chiết khấu, trạng thái giao dịch | 2 lượt, đều về đối chiếu tiền |

Prompt hiện đã có câu "cộng hệ quả của CÙNG giao dịch ở sắc thuế/nghĩa vụ khác", nhưng model không làm theo. Spec này đổi cách làm: model khai khía cạnh theo một danh mục cố định, còn **code** bắt tìm những khía cạnh chưa có nguồn.

## 2. Mục tiêu và ràng buộc
- Nằm sau cờ agent hiện tại (`tax_qa_agent_answer_enabled`); luồng cũ không đổi.
- **Một biến:** chỉ thêm `aspects` và quy tắc bắt tìm. `cases`, checker, lượt sửa, dựng `ChatResponse`, ngân sách thời gian và các giới hạn đều giữ nguyên.
- Danh mục khía cạnh là chung cho mọi câu hỏi, không chứa nội dung riêng của câu nào. Không đưa câu hỏi hay đáp án của bộ đo vào prompt, code hoặc test.
- Không đổi `ChatResponse`, BE, FE, DB.
- Hạn 55 s giữ nguyên.

## 3. Hợp đồng đầu ra: trường `aspects`

### 3.1 Schema (`agent_answer.py`)
```
AspectKind = Literal["asked", "condition", "procedure", "filing", "other_obligation"]

Aspect:
  kind: AspectKind
  aspect: str                 # tên ngắn của khía cạnh
  source: Ref | null          # [C#][Q#] khi NGUỒN đã có câu nêu nó
  search: Search | null       # {query, tax_type} khi chưa có câu nguồn

AgentTurn: thêm aspects: list[Aspect]   (bắt buộc, strict JSON; các trường cũ giữ nguyên)
```

### 3.2 Prompt
- `agent_answer.v1.md`: thêm mục `aspects` ngay trước mục `cases` hiện có. Phần còn lại của SYSTEM giữ nguyên văn.
- `agent_revise.v1.md`: SYSTEM vẫn phải trùng với `agent_answer.v1.md`; có test kiểm.

Nội dung mục mới:

> 0. aspects: trước khi trả lời, xét lần lượt 5 loại khía cạnh mà người làm thuế/kế toán phải giải quyết để xử lý đúng tình huống: asked (điều người dùng hỏi trực tiếp); condition (điều kiện hoặc trường hợp làm đổi kết luận); procedure (thủ tục, hồ sơ, chứng từ phải lập, lưu hoặc xử lý); filing (kê khai, thời điểm, kỳ, quyết toán); other_obligation (hệ quả của cùng giao dịch ở sắc thuế/nghĩa vụ khác: thuế GTGT, thuế TNDN, thuế TNCN, hóa đơn, kế toán). Mỗi khía cạnh cần cho tình huống này ghi một mục; loại nào không áp dụng thì bỏ. source là [C#][Q#] của câu nguồn nêu nó nếu NGUỒN có; nếu chưa có thì source=null và search là query ngắn để tìm đúng điều khoản đó, tax_type là mã sắc thuế của điều khoản. Chỉ ghi một khía cạnh vào missing sau khi đã tìm: khía cạnh đã tìm (truy vấn có trong searches_done của bản nháp) mà vẫn chưa có câu nguồn thì search=null và ghi nó vào missing.

Câu này là chỉ dẫn chung, không nêu ví dụ lấy từ bộ đo. Bản đầu có cụm "kể cả chứng từ đã lập" trùng tiêu chí chấm của một câu trong bộ đo; review ngày 01/11 phát hiện nên đã bỏ. Test `test_agent_prompts_carry_no_wording_of_the_eval_rubric` chặn mọi chuỗi 4 từ trùng với `check` của bộ đo xuất hiện trong prompt agent.

## 4. Code bắt tìm (`agent_research`)

### 4.1 Hàm thuần mới (`agent_answer.py`)
- `aspect_searches(turn, done: set[str]) -> list[Search]`:
  - lấy `search` của các khía cạnh có `source is None` và `search is not None`;
  - bỏ truy vấn đã chạy, so theo khóa chuẩn hóa (`normalize(query)` của `domain/citations`);
  - bỏ trùng trong cùng lượt;
  - giữ thứ tự khai báo.
- `round_searches(turn, done) -> list[Search]`: `turn.searches` (bỏ truy vấn đã chạy), rồi `aspect_searches`; cắt ở `MAX_SEARCHES` (2).

### 4.2 Vòng lặp
- Lượt tìm dùng `round_searches(current, done)` thay cho `current.searches`. Sau khi chạy, khóa của các truy vấn được thêm vào `done`.
- **Điều kiện dừng:** dừng khi `round_searches(...)` rỗng hoặc đã hết lượt. Trước đây vòng lặp dừng ngay khi `current.searches` rỗng.
- Giới hạn giữ nguyên: `MAX_ROUNDS = 2`, `MAX_SEARCHES = 2`, `MAX_NEW_PER_ROUND = 3`, 3000 token thêm. Ngân sách thời gian (`has_time`, `bound`) giữ nguyên.
- Lượt sau một lượt tìm vẫn nhận bản nháp của lượt trước. Trường `searches_done` giờ là **mọi** truy vấn thực sự đã chạy từ đầu lượt chat, theo thứ tự, gồm cả truy vấn sinh từ khía cạnh. Thêm trường `aspects` của lượt trước, để model biết khía cạnh nào đã tìm.
- Ở lượt cuối (hết lượt tìm), các `search` của khía cạnh bị bỏ qua và model phải trả lời như cũ.

### 4.3 Nhật ký
- Mỗi mục `agent_searches` của lượt tìm ghi thêm `"from_aspects": [query…]` (các truy vấn sinh từ khía cạnh).
- `turn_outputs` đã chứa `aspects` của từng lượt.

## 5. Lỗi
Giữ nguyên spec nền §6.2. Nếu model trả `aspects` sai schema thì cả lượt lỗi `ValidationError`, xử lý như lượt lỗi hiện nay: lượt đầu trả lỗi, lượt sau dùng lượt trước.

## 6. Kiểm thử offline (`tests/unit/test_agent_answer.py`)
1. `AgentTurn` nhận `aspects` hợp lệ, từ chối `kind` lạ và trường thừa. Các helper test `turn()` có `aspects=[]` mặc định.
2. `aspect_searches`: chỉ lấy khía cạnh chưa có nguồn và có truy vấn; bỏ truy vấn đã chạy (khác hoa thường hoặc khoảng trắng vẫn coi là trùng); bỏ trùng; giữ thứ tự.
3. `round_searches`: truy vấn của model đi trước; cắt ở 2.
4. `agent_research`:
   - model không đề nghị tìm nhưng có khía cạnh chưa có nguồn → vẫn chạy một lượt tìm với truy vấn của khía cạnh, rồi gọi model lượt sau;
   - khía cạnh đã tìm ở lượt trước không được tìm lại;
   - khi mọi khía cạnh đã có nguồn và model không đề nghị tìm → dừng sau 1 lượt;
   - hết lượt tìm → lượt cuối vẫn phải trả lời;
   - ngân sách thời gian vẫn cắt lượt tìm như cũ;
   - nhật ký có `from_aspects`.
5. Prompt: mục `aspects` có mặt với đủ 5 loại; SYSTEM của revise trùng với answer.
6. Đủ bộ unit test xanh, `ruff` sạch.

## 7. Đo (có phí, xin duyệt từng đợt)
1. 5 câu của nhóm (008, 021, 022, 037, 047) qua BE: khoảng 0,05 USD.
2. Nếu nhóm cải thiện rõ: đủ 50 câu qua BE, khoảng 0,37 USD.

**Đạt khi:**
- tổng số câu đạt tăng so với 39–40/50;
- không câu đang đạt nào thành sai;
- không câu nào `deadline_exceeded`;
- số câu bị bỏ checker không tăng rõ (hiện 6/50);
- p90 độ trễ không vượt 52 s.

## 8. Rủi ro
| Rủi ro | Cách giảm |
|---|---|
| Thêm lượt tìm làm tăng độ trễ, nhiều câu bị bỏ checker hơn | Giới hạn lượt và ngân sách giữ nguyên; đo p90 và số lần bỏ checker trên cả bộ. |
| Khía cạnh mở rộng sang nội dung không được hỏi, câu trả lời dài hơn, checker gắn cờ nhiều hơn | Prompt yêu cầu chỉ ghi khía cạnh "cần cho tình huống này"; đo câu đang đạt có bị hỏng hay không. |
| Truy vấn của khía cạnh chiếm chỗ truy vấn của model | Truy vấn của model luôn đi trước. |
| Model khai `aspects` hình thức (mọi mục đều có `source`) | Ghi `aspects` vào trace để kiểm tra; nếu xảy ra thì chẩn đoán lại trước khi sửa tiếp. |

## 9. Ngoài phạm vi
- Truy hồi xếp hạng trượt (032), kho thiếu nguồn (036), tổng hợp (023, 025), rewrite (029).
- Ngữ cảnh sản phẩm ERP.
- Kiểm `missing` bằng code (không ánh xạ được văn bản `missing` sang khía cạnh một cách tin cậy).
