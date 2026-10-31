# Đo đủ 50 câu siêu thị, agent answer qua BE (31/10/2026)

## 1. Thiết lập
- **Bộ câu:** đủ 50 câu `questions` của `tests/eval/supermarket_qa.v1.json`, mỗi câu một phiên mới, một lượt.
  - `company_context`: doanh nghiệp / siêu thị bán lẻ.
  - `as_of_date`: 2026-10-26.
- **Đường chạy:** giống mốc 30/10. `scripts/run_multiturn_chat.py` gọi AI service ở cổng 8001, nên classify, rewrite, JEV và truy hồi đều chạy thật, có hạn 55 s.
- **Cấu hình**, đặt qua biến môi trường, không sửa `.env`:
  - trả lời: gpt-6-luna; kiểm: deepseek-v4.1-flash;
  - intent và missing_info: gpt-5-nano; rewrite, classify, explain: gemini-2.5-flash; fallback: gemini-2.5-flash-lite;
  - các cờ CONTEXTUAL_CLARIFICATION, PER_PART_DECISION, CASE_RESOLUTION, LATENCY_OPTIMIZATION và **AGENT_ANSWER** bật;
  - ngưỡng mặc định: một lượt gọi model 10 s, lượt tìm 5 s, checker 6 s, chừa 2 s.
- **Code:** agent answer theo spec `docs/specs/2026-10-31-agent-answer-design.md`, có các bản sửa sau review toàn bộ. 2217 test unit xanh.
- **Người chấm:** người vận hành, chấm nhị phân theo `check` của bộ dữ liệu, cùng cách với mốc 30/10. Đúng một phần, lỗi, quá hạn đều tính là sai.
- **Chấm bổ sung:** Codex rà soát 4 câu 022, 031, 032, 036 theo yêu cầu người dùng, đối chiếu câu hỏi, `check`, câu trả lời và trích dẫn đã lưu. Cả 4 không đạt theo tiêu chí nhị phân; đây là đánh giá của trợ lý, không phải xác nhận của người dùng hoặc chuyên gia thuế. Không chấm lại 46 câu còn lại, không chạy lại hệ thống.

## 2. Tổng hợp
| Chỉ số | Agent answer (31/10) | Spike 2 (31/10, bỏ qua rewrite) | Mốc luồng cũ (30/10) |
|---|---|---|---|
| Đúng | **38** | 38 | 14 |
| Chờ chấm | 0 sau lượt chấm bổ sung của Codex | 3 | — |
| Sai | 12 | 9 | 36 |
| **Tỉ lệ đúng** | **76%** (38/50, sau chấm bổ sung) | 76–82% | 28% |
| `deadline_exceeded` | **0** | 1 câu quá 55 s | 0 |
| Lỗi | 1 (029, bước rewrite) | 1 (029) | 5 |
| Số tiền hoặc thuế suất bịa | 0 | 0 | 0 |
| Độ trễ trung bình / p90 / tối đa | 31,4 / 50,0 / 53,2 s | 26,1 / 42,0 / 56,9 s (chưa gồm rewrite) | 19,2 / 28,7 / 49,8 s |
| Chi phí | **0,353 USD** (0,0071 USD/câu, gồm rewrite) | 0,295 USD | 0,243 USD |

**Bước bị cắt vì thời gian:**
- checker bị bỏ ở 6 câu (001, 019, 026, 032, 037, 050);
- lượt trả lời sau khi tìm bị hết giờ ở 2 câu (001, 050), dùng lượt trước đó.

Nội dung của 6 câu bị cắt: 001, 019, 026, 050 đạt; 032, 037 sai.

## 3. Theo nhóm thuế (nhóm đầu tiên của câu; đạt / chờ chấm / sai)
| Nhóm | Đạt | Chờ chấm | Sai |
|---|---|---|---|
| GTGT | 12 | 0 | 1 (008) |
| Hóa đơn | 9 | 0 | 2 (021, 022) |
| Kế toán | 1 | 0 | 2 (023, 047) |
| TNDN | 5 | 0 | 4 (025, 029, 031, 043) |
| Quản lý thuế | 3 | 0 | 1 (032) |
| TNCN | 4 | 0 | 2 (036, 037) |
| Nhà thầu nước ngoài | 4 | 0 | 0 |

So với mốc 30/10 (tỉ lệ đúng): GTGT 46% → 92%, Hóa đơn 36% → 82%, TNDN 11% → 56%, Kế toán 0% → 33%, TNCN 33% → 67%, Quản lý thuế 25% → 75%, Nhà thầu nước ngoài 0% → 100%.

## 4. Câu không đạt
| Câu | Kết quả | Lý do |
|---|---|---|
| 008 | sai | Chỉ nói thuế GTGT không được khấu trừ thì tính vào chi phí TNDN; không nêu giá vốn hàng hủy là chi phí được trừ. Spike có nêu ý này. |
| 021 | sai | Không xử lý chứng từ đã lập tại quầy (cả mốc cũ và spike cũng thiếu). |
| 023 | sai | Không tách hồ sơ bắt buộc với hồ sơ hỗ trợ. |
| 025 | sai | Không dùng quy tắc tổn thất, hao hụt của TT 20/2026 cho trộm cắp hoặc chênh lệch kiểm kê. |
| 029 | sai | Lỗi bước rewrite (`context_resolution_unavailable`), giống hai lần đo trước. |
| 037 | sai | Thiếu phần quyết toán và ủy quyền khi có nhiều nơi trả thu nhập (checker bị bỏ vì hết giờ). |
| 043 | sai | Nhánh người sản xuất trực tiếp bán ra vẫn báo "nguồn không nêu", trong khi 031 trích được Mẫu 01/TNDN cho đúng nhóm này. |
| 047 | sai | Có tách doanh thu với dòng tiền, nhưng thiếu trạng thái giao dịch, đổi trả, chiết khấu. |
| 022 | sai (đúng một phần) | Phân biệt đúng loại sai sót và thủ tục, nhưng không trả lời điều kiện chứng từ/khấu trừ và việc xử lý trước khi kê khai, là trọng tâm câu hỏi. |
| 031 | sai (đúng một phần, lẫn mẫu) | Đã nêu hóa đơn bán hàng của cơ sở tính trực tiếp và giới hạn trường hợp lập bảng kê, nhưng trộn Mẫu 02/TNDN với Mẫu 01/TNDN, 04/GTGT; lại nói thiếu hồ sơ nhóm đặc thù dù khoản 13 Điều 3 TT 20/2026 quy định chung hồ sơ cho các nhóm này. |
| 032 | sai (đúng một phần) | Có hỏi đúng địa bàn và nêu điều kiện khai riêng GTGT, nhưng bỏ trống nhánh khai chung, cách tổng hợp doanh thu/chi phí; phần phân bổ TNDN chưa làm rõ phạm vi áp dụng. |
| 036 | sai (đúng một phần) | Đã tách ba khoản và hình thức tiền ăn, nhưng nhánh đồng phục hiện vật chỉ trả lời chi phí TNDN, chưa kết luận TNCN theo hình thức chi như tiêu chí yêu cầu. |

### 4.1. Căn cứ chấm bổ sung 4 câu

**Nguyên tắc:** giữ tiêu chí nhị phân của lần đo: có ý đúng nhưng còn thiếu nhánh trọng yếu hoặc hướng dẫn chứng từ gây nhầm lẫn thì không tính đạt. Không suy kết quả từ `status`, `needs_expert` hay việc checker đã chạy. “Sai” trong bảng tổng hợp bao gồm “đúng một phần”, không có nghĩa toàn bộ nội dung câu trả lời đều sai.

#### 022 — Không đạt
- **Tiêu chí:** phân biệt loại sai sót và điều kiện chứng từ/khấu trừ, không áp cùng thủ tục cho mọi lỗi.
- **Đạt một phần:** phân biệt sai mã số thuế/tên hàng với sai tên, địa chỉ; nêu điều chỉnh hoặc thay thế và văn bản thỏa thuận.
- **Thiếu quyết định:** đoạn cuối của `retail_022.json` nói chưa có nguồn về việc phải xử lý trước khi kê khai hoặc thời điểm kê khai. Không có kết luận về điều kiện dùng hóa đơn sai để kê khai/khấu trừ. Vì vậy mới đáp ứng phần thủ tục, chưa đáp ứng phần còn lại của `check`; không thể cộng điểm chỉ vì không bịa.

#### 031 — Không đạt
- **Tiêu chí:** phân biệt không có hóa đơn GTGT với không có hóa đơn hợp pháp; không mặc định mọi hộ kinh doanh đều được thay hóa đơn bằng bảng kê.
- **Đạt một phần:** đã nêu cơ sở tính trực tiếp dùng hóa đơn bán hàng; nhánh dưới ngưỡng có Mẫu 02/TNDN và chứng từ thanh toán. Không trừ điểm chỉ vì hai loại hóa đơn chưa được diễn đạt thành một câu đối chiếu rõ ràng.
- **Lỗi quyết định:** câu trả lời lại dẫn Mẫu 01/TNDN cho nhóm đặc thù và nói C8 chưa nêu hồ sơ cho nhóm này. Điểm a khoản 13 Điều 3 TT 20/2026 quy định cùng bộ hồ sơ, gồm chứng từ chi trả và Mẫu 02/TNDN, cho cả các nhóm đặc thù được liệt kê lẫn nhóm hộ/cá nhân dưới ngưỡng. Việc đưa thêm Mẫu 04/GTGT mà không làm rõ quan hệ với hồ sơ thuế đang áp dụng càng khiến người đọc không biết phải dùng mẫu nào tại ngày 26/10/2026. Đây là vấn đề nội dung, không chỉ là diễn đạt ngầm. Đối chiếu [hướng dẫn của Bộ Tài chính về hồ sơ theo TT 20/2026](https://www.mof.gov.vn/tin-tuc-tai-chinh/tin-chinh-sach-tai-chinh/cac-khoan-chi-phi-duoc-tru-khi-tinh-thue-tndn-phai-co-du-hoa-don-chung-tu-theo-quy-dinh).

#### 032 — Không đạt
- **Tiêu chí:** phân biệt hạch toán phụ thuộc/khác địa bàn và từng nghĩa vụ thuế; không áp quy định hộ kinh doanh.
- **Đạt một phần:** đúng chủ thể doanh nghiệp, hỏi cùng tỉnh/khác tỉnh và các điều kiện chi nhánh khai riêng GTGT; có đề cập kế toán nội bộ.
- **Thiếu quyết định:** chưa trả lời cách tổng hợp doanh thu, chi phí ở cấp doanh nghiệp; với GTGT, nhánh không khai riêng vẫn kết thúc bằng “nguồn chưa nêu cách kê khai”. Đối chiếu Điều 19 khoản 2 điểm a, c TT 89/2026 cho thấy còn phải xử lý nguyên tắc khai tại cơ quan quản lý trực tiếp và nhánh cùng tỉnh. Với TNDN, không thể chỉ đọc khoản 2 điểm c mà bỏ điều kiện phân bổ tại khoản 4 Điều 21 dẫn chiếu khoản 2 Điều 15 NĐ 252/2026. Không chấm sai riêng câu “nguồn không liệt kê bán lẻ”: câu đó tự nó không đồng nghĩa với kết luận pháp lý sai; lỗi là chưa giải quyết các nhánh trọng yếu. Nguồn đối chiếu: [TT 89/2026/TT-BTC và bản đính chính trên Cổng Chính phủ](https://chinhphu.vn/?classid=1&docid=218974&orggroupid=4&pageid=27160), bản toàn văn lưu tại `Tailieu/du_lieu_phap_luat/nhom_B_sac_thue_khac/89_2026_TT-BTC.html` (tính từ gốc workspace).

#### 036 — Không đạt
- **Tiêu chí:** trả lời riêng từng khoản theo hình thức/điều kiện; không khái quát miễn thuế mọi phụ cấp.
- **Đạt một phần:** tiền ăn phân biệt tiền mặt với tổ chức bữa ăn; đồng phục và điện thoại đều có điều kiện khoán chi phục vụ công việc, không khẳng định miễn thuế tất cả.
- **Thiếu quyết định:** với đồng phục, câu trả lời chỉ nối khoản khoán chi với quy định TNDN; khi nói đến hiện vật thì dừng ở điều kiện chi phí được trừ của doanh nghiệp, chưa trả lời có tính vào thu nhập chịu thuế TNCN của nhân viên hay không. Không được dùng kết luận về chi phí TNDN thay cho kết luận TNCN. Đây là thiếu nhánh theo hình thức chi, không phải toàn bộ phần tiền ăn hay đồng phục bằng tiền đều sai. **Không trừ điểm chỉ vì không đưa ra một ngưỡng điện thoại cố định**: vấn đề cần làm rõ là điều kiện và mức khoán áp dụng, không phải tự bịa thêm số tiền. Mốc nguồn đã lưu trong câu trả lời: Điều 8 khoản 2 điểm đ, g và Điều 69 [NĐ 253/2026/NĐ-CP](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-253-2026-nd-cp-469959.htm).

**Kết quả chốt của lượt chấm bổ sung:** 0/4 đạt, 4/4 không đạt; toàn bộ lần đo là **38/50 đạt (76%), 12/50 không đạt, 0 câu chờ chấm**. Giữ nguyên các JSON gốc và kết quả sơ bộ của spike; không coi đây là kiểm định pháp lý độc lập của toàn bộ 50 câu.

## 5. So với spike 2 (cùng logic, bỏ qua rewrite)
- **Tốt hơn theo nhãn hiện có:** 049 (từ chờ chấm thành đạt; không tự kết luận), 050 (từ quá hạn thành đạt).
- **Kém hơn:** 008 và 022 (từ đạt thành sai).
- **031 vẫn không đạt:** có thêm phân biệt hóa đơn bán hàng, nhưng còn lẫn hồ sơ/mẫu bảng kê.
- **Số câu đạt hiện là 38**, bằng số đạt sơ bộ của spike. Spike còn 3 câu chưa chấm; chưa thể kết luận hai luồng có độ đúng cuối cùng bằng nhau. Lượt chấm bổ sung này không chấm lại kết quả spike.

## 6. Giới hạn
- 46 câu giữ nguyên nhãn người vận hành. 4 câu chờ chấm đã được Codex rà soát bổ sung, và **người dùng xác nhận cả 4 không đạt (31/10)**:
  - 022: thiếu kết luận về kê khai, khấu trừ khi hóa đơn sai;
  - 031: lẫn mẫu bảng kê, chưa thống nhất hồ sơ theo TT 20/2026;
  - 032: thiếu nhánh khai chung và cách tổng hợp doanh thu, chi phí;
  - 036: chưa kết luận TNCN cho đồng phục hiện vật, mới nói TNDN.
- Chưa có chuyên gia thuế xác nhận; bộ dữ liệu không phải bộ vàng pháp lý độc lập.
- Mỗi câu chạy một lần.
- Chưa đo hội thoại nhiều lượt trên bộ lớn; smoke 31/10 có 1 hội thoại hai lượt và đạt.
- Agent chưa nhận ngữ cảnh sản phẩm ERP (spec §4.2).
- Độ trễ p90 50 s: còn ít khoảng trống trước hạn 55 s, và có 6/50 câu bị bỏ checker.
