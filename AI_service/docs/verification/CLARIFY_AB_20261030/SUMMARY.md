# Hỏi lại theo ngữ cảnh: đo trước/sau (30/10/2026)

## 1. Thiết lập
- Cả hai nhánh chạy trên cùng mã: HEAD `536de25` cộng các thay đổi chưa commit. 16 artifact có cùng bộ `source_sha256`.
  - Mã này đã gồm bản refactor state của phiên song song (giữ nguyên hành vi). Vì vậy nhánh "trước" là câu hỏi mẫu chạy trên mã state mới, không phải commit 536de25.
- Model giống hệt arm L2: Luna trả lời, DeepSeek v4.1 Flash kiểm chứng; gemini-2.5-flash cho rewrite/classify/explain; không dùng GPT-4.1.
  - Các cờ TAX_QA_* lấy từ `.env`.
  - **Chỉ khác `TAX_QA_CONTEXTUAL_CLARIFICATION_ENABLED`:** false (answer v17, câu hỏi mẫu) hoặc true (answer v18, model tự viết).
  - Đã kiểm model và prompt_version trong `ai_traces` cho từng lượt.
- Mỗi nhánh 9 lượt, cùng thứ tự:
  - 7 câu siêu thị, mỗi câu một phiên mới: retail_001, 019, 024, 038, 039, 035, 050;
  - kịch bản CIT 2 lượt.

## 2. Từng lượt
| Lượt | V17: nội dung hiển thị | Nhãn V17 | V18: nội dung hiển thị | Nhãn V18 |
|---|---|---|---|---|
| retail_001 | Lỗi rewrite (5 unit > giới hạn 4) | lỗi, không do tính năng | Cùng lỗi | lỗi, không do tính năng |
| retail_019 (POS mất mạng) | «Bên bán cung cấp hóa đơn bán hàng, hóa đơn GTGT hay chưa có hóa đơn nào?» | lạc đề | «Anh/chị cho biết siêu thị đang sử dụng hóa đơn điện tử có mã hay không có mã của cơ quan thuế?», kèm 2 lựa chọn có trích dẫn | **đúng chủ đề** |
| retail_024 (hủy hàng hết hạn) | «Hàng hóa hoặc tài sản được sử dụng vào mục đích gì?» | lạc đề | Cùng câu mẫu: bộ kiểm chứng đổi sang hỏi lại | lạc đề |
| retail_038 (quyết toán thay) | «Hàng hóa đã được bàn giao hoặc dịch vụ đã hoàn thành chưa…?» | lạc đề | Cùng câu mẫu: bộ kiểm chứng đổi sang hỏi lại | lạc đề |
| retail_039 (phần mềm POS nước ngoài) | «Khoản tiền hoặc giao dịch đang hỏi thuộc loại nào?» | đúng một phần | «Anh/chị cho biết dịch vụ phần mềm/POS được thực hiện ở đâu và có tiêu dùng tại Việt Nam không?», kèm 2 lựa chọn có trích dẫn | **đúng chủ đề** |
| retail_035 (lao động thời vụ) | «Khoản tiền hoặc giao dịch đang hỏi thuộc loại nào?» | lạc đề | Câu model viết bị loại vì chỉ có 1 lựa chọn, nên hiện câu mẫu «…cá nhân cư trú hay không cư trú…?» | đúng một phần |
| retail_050 (đổi địa chỉ / đóng chi nhánh) | «…hạch toán phụ thuộc hay độc lập…?» | đúng một phần | Cùng câu mẫu: bộ kiểm chứng đổi sang hỏi lại | đúng một phần |
| CIT lượt 1 | «Thu nhập tính thuế của kỳ tính thuế đang hỏi là bao nhiêu?…» | đúng chủ đề | «Anh/chị cho biết thu nhập tính thuế TNDN của công ty trong năm 2026 là bao nhiêu?» | đúng chủ đề |
| CIT lượt 2 | 15%, 75 triệu đồng | trả lời đúng | 15%, 75 triệu đồng | trả lời đúng |

Lựa chọn hiển thị ở V18:
- **retail_019:** lựa chọn "hóa đơn có mã" và "hóa đơn không có mã", mỗi lựa chọn trích nguyên văn NĐ 254/2026/NĐ-CP.
- **retail_039:** lựa chọn "dịch vụ thuộc phạm vi áp dụng" và "thực hiện ở nước ngoài, không tiêu dùng tại Việt Nam", trích TT 20/2026/TT-BTC.
- Không lựa chọn nào hiện kèm thuế suất. Không câu hỏi nào do model viết chứa số mà người dùng không nêu.

## 3. Tổng hợp
| Chỉ số | V17 | V18 |
|---|---|---|
| Lượt hỏi lại | 7 | 7 |
| Hỏi lại đúng chủ đề | 1 | **3** |
| Đúng một phần | 2 | 2 |
| Lạc đề | 4 | **2** |
| CIT lượt 2 trả lời đúng | 1/1 | 1/1 |
| Câu hỏi do model viết có số hoặc % tự thêm | – | 0 |
| Độ trễ trung bình / tối đa | 17,4 s / 25,0 s | 22,1 s / 43,0 s |
| Chi phí | 0,0428 USD | 0,0476 USD |

**Tỉ lệ phải dùng câu mẫu ở V18:**
- Trên các lượt đi qua nhánh case: 1/4 = **25%** (mục tiêu dưới 20%).
- Tính trên mọi lượt hỏi lại: model tự viết 3/7 câu. Ba lượt 024, 038 và 050 là do **bộ kiểm chứng** đổi câu trả lời sang hỏi lại, nên chưa đi qua đường viết câu hỏi theo ngữ cảnh.

## 4. Kết luận
- **Khi model viết được câu hỏi, chất lượng tốt hơn rõ:**
  - retail_019 và retail_039 hỏi đúng dữ kiện quyết định, dùng đúng từ của người dùng;
  - mỗi lựa chọn có nguồn thật;
  - không có con số tự thêm.
- **CIT không bị ảnh hưởng xấu.**
- **Còn hai lỗ hổng:**
  - (a) Lượt hỏi lại do bộ kiểm chứng quyết định vẫn dùng câu mẫu. retail_038 lạc đề ở cả hai nhánh.
  - (b) Tỉ lệ dùng câu mẫu 25% vượt mục tiêu, do bước kiểm loại câu chỉ có một lựa chọn (retail_035).
- **Độ trễ và chi phí V18 tăng** (+4,7 s, +0,005 USD). Nguyên nhân chủ yếu là ở 024/038/050 model trả lời trước rồi mới bị bộ kiểm chứng chuyển sang hỏi lại. Có thể chỉ là biến động của một lần chạy.

## 5. Hạn chế
- Mẫu nhỏ, chạy một lần; người chấm là người vận hành.
- retail_001 lỗi ở bước rewrite ở cả hai nhánh nên không đánh giá được.
- Chi phí lấy từ `ai_traces`, không phải hóa đơn.
