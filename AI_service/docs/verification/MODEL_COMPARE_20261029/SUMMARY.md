# So sánh model trả lời GPT-4.1 và GPT-6 Luna trên cùng code (29/10/2026)

**Kết luận ngắn:** chưa so sánh được chất lượng. Nhánh B (`openai/gpt-6-luna`) lỗi định tuyến OpenRouter ở cả 17/17 lượt: HTTP 404 "No endpoints found that can handle the requested parameters", bị loại ở bước `Filter by Parameters`. Kết quả này không phản ánh chất lượng của GPT-6 Luna. Nhánh A (GPT-4.1) chạy đủ và được chấm dưới đây.

## 1. Thiết lập
- Code: HEAD `536de2542febb55157725ea74c5feab298fff10e`, working tree còn thay đổi chưa commit. Mỗi artifact lưu `source_sha256` của tax_qa, prompts, persistence và llm. Không sửa code giữa hai nhánh.
- Prompt giống nhau ở hai nhánh: answer v17, support v17, intent v4, rewrite v19, clarify v2, missing_info v1, conversation v2. JEV bật. Hạn chờ 55 s; trả lời sinh lại tối đa 1 lần.
- Model cố định, đặt qua biến môi trường của tiến trình BE; `.env` không bị sửa:
  - intent và missing_info: gpt-5-nano;
  - rewrite, classify, explain, verify: gemini-2.5-flash;
  - summary: gemini-2.5-flash-lite;
  - answer_fallback: để rỗng;
  - fallback fast và lite: gpt-4.1-mini; fallback strong: gemini-2.5-pro.
  - **Chỉ `MODEL_ANSWER` khác nhau:** A = openai/gpt-4.1, B = openai/gpt-6-luna.
- Đầu vào giống nhau, mỗi nhánh 17 lượt:
  - 12 câu siêu thị (`supermarket_qa.v1.json`), mỗi câu một phiên: retail_001, 004, 013, 019, 024, 029, 035, 038, 039, 045, 049, 050. Bốn câu 035, 045, 049, 050 kỳ vọng hỏi lại hoặc từ chối.
  - Kịch bản CIT_TAXABLE_INCOME (2 lượt) và CIT_FOLLOWUP_TOPIC (3 lượt).

## 2. Kết quả từng lượt, nhánh A (nhánh B lượt nào cũng `answer_unavailable` do 404)
| Lượt | Trạng thái | Chấm | Trễ (s) | Phí (USD) |
|---|---|---|---|---|
| retail_001 | needs_clarification | Đúng một phần: hỏi sơ chế hay chế biến nhưng không giải thích cách phân loại, không có trích dẫn | 24,3 | 0,0352 |
| retail_004 | insufficient_evidence | Từ chối sai: checker lỗi schema 2 lần | 19,4 | 0,0250 |
| retail_013 | insufficient_evidence | Từ chối sai: checker lỗi chỉ số trích dẫn | 23,7 | 0,0323 |
| retail_019 | insufficient_evidence | Từ chối sai: checker lỗi schema | 27,7 | 0,0267 |
| retail_024 | insufficient_evidence | Từ chối sai: checker lỗi `rule_evidence too_long` | 23,8 | 0,0326 |
| retail_029 | insufficient_evidence | Từ chối sai: checker lỗi schema | 27,5 | 0,0369 |
| retail_035 | insufficient_evidence | Từ chối sai: kỳ vọng hỏi số tiền mỗi lần trả | 24,6 | 0,0309 |
| retail_038 | needs_clarification | Sai: hỏi phương pháp tính thuế, không liên quan đến ủy quyền quyết toán TNCN | 14,6 | 0,0267 |
| retail_039 | needs_clarification | Đúng một phần: lý do đúng (giao dịch qua nền tảng TMĐT), nhưng câu hỏi lại quá chung | 17,2 | 0,0265 |
| retail_045 | answered | Đúng một phần: liệt kê các thuế ở khâu nhập khẩu, nhưng không báo kho thiếu nguồn hải quan; một trích dẫn lệch nội dung | 20,7 | 0,0289 |
| retail_049 | insufficient_evidence | Từ chối đúng: kho chưa có nguồn về đăng ký kinh doanh | 18,4 | 0,0243 |
| retail_050 | insufficient_evidence | Từ chối sai: kỳ vọng hỏi chọn nhánh | 24,6 | 0,0384 |
| CIT taxable, lượt 1 | needs_clarification | Đúng: hỏi thu nhập tính thuế | 20,7 | 0,0285 |
| CIT taxable, lượt 2 | answered | Đúng: 15%, 500 triệu × 15% = 75 triệu; dẫn 113/VBHN-VPQH và 19/VBHN-BTC | 28,2 | 0,0417 |
| CIT follow-up, lượt 1 | answered | Đúng: 75 triệu | 20,1 | 0,0324 |
| CIT follow-up, lượt 2 | answered | Đúng: 800 triệu × 15% = 120 triệu | 39,4 | 0,0425 |
| CIT follow-up, lượt 3 (hóa đơn) | insufficient_evidence | Từ chối sai: checker lỗi schema | 14,9 | 0,0203 |

## 3. Tổng hợp
| Chỉ số | A: GPT-4.1 | B: GPT-6 Luna |
|---|---|---|
| Đúng / đúng một phần / sai | 4 / 3 / 1 | không chấm được |
| Từ chối đúng / từ chối sai | 1 / 8 | không áp dụng |
| Trạng thái | 4 answered, 4 needs_clarification, 9 insufficient_evidence | 17 error |
| Độ trễ trung bình / tối đa | 22,9 s / 39,4 s | 6,0 s / 14,4 s (dừng sớm vì lỗi) |
| Phí | 0,5298 USD | 0,0525 USD (chỉ các bước trước answer) |
| Số lần sửa schema | 29: checker 21 lỗi và 6 sửa được, answer 1, rewrite 1 | 1 |
| Thử lại | 12 lần thử lại checker, 0 lần sinh lại câu trả lời | 0 |

Tổng chi phí: 0,5823 USD.

## 4. Nhận xét
1. **GPT-6 Luna chưa chạy được với gateway hiện tại.** OpenRouter có 7 endpoint ban đầu; sau các bước lọc vùng và tier còn 2, rồi bị loại hết ở bước lọc tham số. Gateway gửi `require_parameters=true`, `temperature`, `response_format` dạng json_schema và chính sách `data_collection`. Một lần gọi thử trực tiếp không kèm chính sách provider thì Luna trả lời bình thường, kể cả với json_schema strict. Muốn chạy được phải sửa gateway, mà gateway thuộc vùng file của phiên song song.
2. **Lỗi chính của nhánh A nằm ở checker, không ở model trả lời.** 9/17 lượt dừng ở `insufficient_evidence` vì `verify_citation_support` (gemini-2.5-flash) vi phạm schema `CaseCheckedSupport` cả hai lần, nên bản nháp của GPT-4.1 không đến được người dùng. Chỉ retail_049 là chặn đúng.
3. Các câu TNDN có số liệu đều đúng và trích dẫn đúng văn bản.
4. Câu hỏi lại hiện cho người dùng đôi khi quá chung (retail_038, retail_039).

## 5. Hạn chế
- Mẫu nhỏ (17 lượt) và chỉ chạy một lần.
- Người chấm là người vận hành, không độc lập. Dataset không phải đáp án pháp lý.
- Không kết luận model nào tốt hơn, cũng không kết luận GPT-4.1 luôn đúng.
- Phí lấy từ `ai_traces` (`usage.cost`), không phải hóa đơn tài khoản.

## 6. Nhánh C (GPT-4.1 trả lời + DeepSeek kiểm chứng): dừng giữa chừng
Người dùng dừng nhánh này vì GPT-4.1 tốn phí. Đã chạy 8 phiên; artifact nằm trong `C_verify-deepseek/` nhưng không chấm. Phí ghi nhận khoảng 0,115 USD. Model kiểm chứng đúng là DeepSeek (đối chiếu `ai_traces`). Lý do dừng: chuyển sang thí nghiệm rẻ hơn, giữ model trả lời là Luna (mục 7).

## 7. Luna + đổi model kiểm chứng (L1/L2)

### 7.1. Thiết lập
- Code: HEAD `536de25…`, working tree còn thay đổi chưa commit. `source_sha256` giống nhau ở cả 34 lượt L1/L2. So với nhánh A, chỉ `gateway.py` khác: bản sửa cho Luna (không gửi temperature, reasoning effort "low"). Chính sách `require_parameters` và `data_collection=deny` giữ nguyên.
- `MODEL_ANSWER=openai/gpt-6-luna`. Các model cố định như nhánh A, trừ fallback fast và lite dùng gemini-2.5-flash-lite (không dùng GPT-4.1 ở đâu cả).
- **Chỉ `MODEL_VERIFY` khác nhau:** L1 = gemini-2.5-flash, L2 = deepseek-v4.1-flash.
- Sau mỗi lượt có kiểm trong `ai_traces` rằng bước trả lời đúng là Luna và bước kiểm chứng đúng model của nhánh. Không lượt nào sai model.

### 7.2. Tổng hợp
| Chỉ số | A: GPT-4.1 + Gemini | L1: Luna + Gemini | L2: Luna + DeepSeek |
|---|---|---|---|
| Đúng / đúng một phần / sai | 4 / 3 / 1 | 2 / 1 / 4 | 6 / 3 / 4 |
| Từ chối đúng / từ chối sai | 1 / 8 | 1 / 9 | 1 / 3 |
| Câu trả lời đến người dùng | 4/17 | 1/17 | 6/17 |
| Lượt có checker lỗi schema / bị chặn vì checker | 15 / 9 | 6 / 5 | 1 / 0 |
| Số lần lỗi "answered must use claim IDs, not new quotes" | 20 | 3 | 0 |
| Độ trễ trung bình / tối đa | 22,9 / 39,4 s | 20,1 / 44,2 s | 18,8 / 31,0 s |
| Phí | 0,530 USD | 0,144 USD | 0,086 USD |

Từng lượt, nhánh L2 so với nhánh A:
- TNDN: L2 tính đúng 75 triệu, 75 triệu và 120 triệu như nhánh A.
- L2 trả lời đúng thêm hai câu mà nhánh A từ chối sai: retail_013 (hóa đơn bán lẻ tại quầy) và câu thời điểm lập hóa đơn trong kịch bản TNDN 3 lượt.
- retail_045 đúng một phần, giống nhánh A.
- Ở nhánh L1, checker Gemini chặn 3 lượt TNDN mà nhánh A trả lời đúng.

### 7.3. Kết luận
1. **Lỗi checker đi theo model kiểm chứng, không theo model trả lời.**
   - Giữ nguyên model trả lời là Luna, Gemini 2.5 Flash lỗi schema ở 6/6 lượt có chạy checker và chặn 5 lượt. Lỗi "claim IDs" vẫn xuất hiện, kèm các lỗi `too_long`, `quote_index` và `case_checks` rỗng.
   - DeepSeek v4.1 Flash chỉ gặp 1 lỗi trong 8 lượt có checker, sửa được, và không chặn lượt nào.
2. **Trên các lượt câu trả lời đến người dùng, Luna cho kết quả tương đương GPT-4.1.** Mẫu chỉ 4–6 lượt nên chưa kết luận được Luna tốt bằng hay hơn.
3. **Còn hai lỗi không do checker:**
   - Luna dừng ở "chưa tìm thấy căn cứ" ở vài câu có nguồn.
   - Câu hỏi lại hiển thị cho người dùng thường là câu mẫu chung. Bước rewrite (Gemini) đôi khi lỗi schema.
4. **Chi phí:** Luna cùng DeepSeek rẻ hơn GPT-4.1 cùng Gemini khoảng 6 lần, và có độ trễ thấp nhất trong ba nhánh.

### 7.4. Hạn chế
- Mỗi nhánh 17 lượt và chỉ chạy một lần. Các bước không tất định nên hai nhánh không ghép cặp hoàn toàn theo từng lượt.
- Nhánh A chạy trên gateway trước bản sửa cho Luna, và fallback của A khác L1/L2.
- Người chấm là người vận hành, không độc lập. Dataset không phải đáp án pháp lý.
- Không kết luận model nào luôn đúng.
