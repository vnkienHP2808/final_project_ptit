# Hỏi lại theo ngữ cảnh với câu hỏi viết kiểu lạ: S18 so với S17 (30/10/2026)

## 1. Thiết lập
- Mã: HEAD `536de25` cộng các thay đổi chưa commit. Cả 36 artifact có chung một bộ `source_sha256`. Mã này đã gồm bản refactor state của phiên song song, nên S17 là câu mẫu chạy trên mã state mới.
- Model, đặt qua biến môi trường, không dùng GPT-4.1:
  - trả lời: Luna;
  - kiểm chứng: DeepSeek v4.1 Flash;
  - rewrite, classify, explain: Gemini 2.5 Flash.
- Hai nhánh chỉ khác cờ `TAX_QA_CONTEXTUAL_CLARIFICATION_ENABLED`: S17 dùng v17 (câu mẫu), S18 dùng v18. Model và prompt_version đã kiểm trong `ai_traces`.
- Đầu vào, mỗi câu một phiên mới:
  - 14 biến thể trong `tests/eval/clarify_style_variants.v1.json`: văn nói, viết tắt, không dấu, sai chính tả, vòng vo, nhiều ý;
  - S18 chạy thêm 7 câu gốc và kịch bản TNDN 2 lượt.
- Nhãn chấm:
  - on_topic: hỏi đúng `decisive_fact`;
  - partial: đúng hướng nhưng chưa trúng dữ kiện quyết định;
  - off_topic: lạc đề;
  - với lượt trả lời, từ chối hoặc lỗi: ghi thêm lượt đó đúng hay sai.

## 2. Từng lượt, 14 biến thể
| Biến thể (style) | S17 | Nhãn S17 | S18 (đường tạo câu hỏi) | Nhãn S18 |
|---|---|---|---|---|
| 001_s1 (viết tắt, không dấu) | Lỗi rewrite (5 unit > 4) | lỗi | Cùng lỗi | lỗi |
| 001_s2 (vòng vo) | Lỗi rewrite (trích `business_type`) | lỗi | Trả lời: 5% cho nông sản sơ chế, 10% (giảm còn 8%) cho hàng còn lại; dẫn 114/VBHN và NĐ 174/2025 | trả lời đúng |
| 019_s1 (sai chính tả) | «Chưa tìm thấy căn cứ…» | từ chối sai | Lỗi answer (source_missing) | lỗi |
| 019_s2 (nhiều ý) | Câu mẫu «Bên bán cung cấp hóa đơn…?» | off_topic | «Chưa tìm thấy căn cứ…» | từ chối sai |
| 024_s1 (viết tắt) | Chuyển chuyên gia (checker lỗi schema) | từ chối sai | Liệt kê hồ sơ hủy hàng, dẫn TT 20/2026 | đúng một phần |
| 024_s2 (vòng vo) | Câu mẫu «Hàng hóa đã được bàn giao…?» | off_topic | Câu dựng từ câu luật, nhưng dẫn nhầm điều về chi phí khôi phục sản xuất | off_topic |
| 035_s1 (không dấu) | Câu mẫu «Khoản tiền hoặc giao dịch…?» | off_topic | Câu dựng từ câu luật, dẫn NĐ 253/2026 Điều 46 khoản 2 (ngưỡng 5 triệu/lần) | on_topic (dạng hỏi chung) |
| 035_s2 (nhiều ý) | Lỗi answer | lỗi | Câu dựng từ câu luật, cùng điều | on_topic (dạng hỏi chung) |
| 038_s1 (sai chính tả) | Câu mẫu «Khoản tiền hoặc giao dịch…?» | off_topic | «…thời điểm công ty thực hiện quyết toán thuế TNCN… là khi nào?» (checker viết) | partial |
| 038_s2 (vòng vo) | Câu mẫu «Khoản tiền hoặc giao dịch…?» | off_topic | Trả lời: không được quyết toán thay vì người lao động đã nghỉ (NĐ 253/2026) | trả lời đúng |
| 039_s1 (viết tắt) | «Chưa tìm thấy căn cứ…» | từ chối sai | Cùng câu từ chối | từ chối sai |
| 039_s2 (nhiều ý) | Lỗi rewrite (UNIT_SOURCES trùng) | lỗi | Cùng lỗi | lỗi |
| 050_s1 (không dấu) | Lỗi rewrite (UNIT_SOURCES trùng) | lỗi | Cùng lỗi | lỗi |
| 050_s2 (vòng vo) | Lỗi rewrite (trích `business_type`) | lỗi | Cùng lỗi | lỗi |

## 3. Bảy câu gốc (chỉ chạy ở S18)
| Câu | Nội dung hiển thị (đường tạo câu hỏi) | Nhãn |
|---|---|---|
| retail_001 | Lỗi answer (source_missing) | lỗi |
| retail_019 | «…hóa đơn điện tử có mã hay không có mã của cơ quan thuế?», 2 lựa chọn trích NĐ 254/2026 (model tự viết) | on_topic |
| retail_024 | Câu mẫu «Hàng hóa hoặc tài sản được sử dụng vào mục đích gì?» | off_topic |
| retail_035 | Hỏi người lao động có cư trú không (model tự viết), nhưng không hỏi số tiền mỗi lần trả | partial |
| retail_038 | Hỏi còn làm việc hay đã nghỉ (model tự viết): hỏi lại điều người dùng đã nói, và gọi nhầm người hỏi là người lao động | partial |
| retail_039 | «Chưa tìm thấy căn cứ…» | từ chối sai |
| retail_050 | Hỏi chi nhánh hay địa điểm kinh doanh (model tự viết): hai lựa chọn trích cùng một câu, chưa tách hai tình huống | partial |

Kịch bản TNDN vẫn đúng: lượt 1 hỏi thu nhập tính thuế, lượt 2 ra 15% và 75 triệu đồng.

## 4. Tổng hợp
| Chỉ số | S17 (14 biến thể) | S18, 14 biến thể | S18, 7 câu gốc | S18, cả 21 lượt |
|---|---|---|---|---|
| Lượt hỏi lại | 5 | 4 | 5 | 9 |
| on_topic / partial / off_topic | 0 / 0 / 5 | 2 / 1 / 1 | 1 / 3 / 1 | 3 / 4 / 2 |
| Trả lời (đúng / đúng một phần) | 0 | 2 / 1 | 0 | 2 / 1 |
| Từ chối sai | 3 | 2 | 1 | 3 |
| Lỗi | 6 | 5 | 1 | 6 |
| Độ trễ trung bình | 18,5 s | 20,2 s | 19,6 s | 20,0 s |
| Chi phí | 0,074 USD | 0,076 USD | 0,034 USD | 0,110 USD |

- Tổng chi phí, gồm TNDN: **0,198 USD**.
- Đường tạo câu hỏi ở S18: model tự viết 4, checker viết 1, dựng từ câu luật 3, câu mẫu 1.
- Không câu hỏi nào chứa con số tự thêm. Không lựa chọn nào gắn thuế suất.

## 5. Kết luận
- **v18 tốt hơn rõ với câu viết kiểu lạ.** Ở S17, cả 5/5 câu hỏi lại đều là câu mẫu lạc đề. Ở S18, 2/4 đúng chủ đề, thêm 2 lượt trả lời đúng.
- **Câu đúng chủ đề ở biến thể phần lớn là câu dựng từ câu luật, dạng hỏi chung.** Với câu văn nói, bước kiểm hay loại câu do model viết. Câu dựng từ câu luật cũng có lúc dẫn nhầm điều (024_s2).
- **Nút thắt lớn nhất là bước viết lại câu hỏi (rewrite v19).** 9/28 lượt biến thể (32%) lỗi ngay ở bước này, vì ba quy tắc kiểm:
  - quá 4 unit;
  - UNIT_SOURCES trùng;
  - trích `business_type` «Doanh nghiệp» từ thông tin công ty như thể đó là lời người dùng.
- **Có 5 lượt từ chối sai**, đều ở các câu về POS và phần mềm nước ngoài.
- **TNDN không bị ảnh hưởng xấu.**

## 6. Hạn chế
- Mẫu nhỏ, chạy một lần, người vận hành tự chấm.
- Lỗi rewrite có tính ngẫu nhiên, nên số lỗi khác nhau giữa hai nhánh không phải do cờ.
- Nhãn on_topic cho câu dựng từ câu luật là cách chấm rộng.
- Chi phí lấy từ `ai_traces`.
