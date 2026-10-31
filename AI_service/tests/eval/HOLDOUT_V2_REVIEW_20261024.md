# Phiếu duyệt 32 câu holdout v2 dự thảo — 24/10/2026

**Trạng thái: 32 draft, 0 câu được duyệt độc lập, chưa gọi model. Không phải kết quả chất lượng.**

Người soạn: Codex, cũng là tác giả code đánh giá. Runtime/prompt được giữ nguyên từ giai đoạn trước; snapshot công cụ đánh giá trước khi viết câu: `67b19da60a25a73ab8f716422224a4f481da9a9bf5d6a12d69dc42d908db0143`.

Cần người duyệt độc lập kiểm tra đáp án, nguồn gốc/hiệu lực, trùng ngữ nghĩa với cả dev/test cũ, loại kết quả mong đợi. Không tự gán approved sau khi xem output model. Các mốc tương lai chỉ kiểm tra văn bản đã ban hành, không chứng nhận mọi quy định tương lai.

JSONL lưu nguyên đoạn nguồn và SHA từng chunk. URL tra cứu nếu có chỉ hỗ trợ tìm bản gốc, chưa có nghĩa toàn bộ nhãn đã được kiểm chứng. Các ca thiếu tài liệu cần duyệt lại ranh giới insufficient_evidence / needs_clarification trước khóa dữ liệu.

Bộ này chưa chạy qua model; không dùng dự thảo để thay prompt/runtime rồi gọi lại cùng bộ là chưa xem. Khi duyệt xong, tạo file reviewed mới và khóa bằng holdout_gate. Runner mặc định chỉ kiểm tra offline; thêm --preflight đọc corpus, --run mới gọi model.

| ID | Nhóm | Family | Căn cứ dự thảo | Trạng thái |
|---|---|---|---|---|
| hv2_001 | single_clause | family_001 | 109/2026/TT-BTC | draft |
| hv2_002 | single_clause | family_002 | 92/VBHN-VPQH | draft |
| hv2_003 | single_clause | family_003 | 99/2025/TT-BTC | draft |
| hv2_004 | single_clause | family_004 | 158/2025/TT-BTC | draft |
| hv2_005 | single_clause | family_005 | 58/2026/TT-BTC | draft |
| hv2_006 | single_clause | family_006 | 99/2025/TT-BTC | draft |
| hv2_007 | temporal_validity | motorcycle_july2025 | 10/2022/NĐ-CP | draft |
| hv2_008 | temporal_validity | motorcycle_july2025 | 175/2025/NĐ-CP | draft |
| hv2_009 | temporal_validity | excise_document_sept2026 | 158/2025/TT-BTC | draft |
| hv2_010 | temporal_validity | excise_document_sept2026 | 136/2026/TT-BTC | draft |
| hv2_011 | temporal_validity | bev_effective_march2027 | 202/2026/NĐ-CP | draft |
| hv2_012 | temporal_validity | bev_effective_march2027 | 202/2026/NĐ-CP | draft |
| hv2_013 | temporal_validity | chief_course_transition2027 | 101/2026/TT-BTC | draft |
| hv2_014 | temporal_validity | chief_course_transition2027 | 101/2026/TT-BTC | draft |
| hv2_015 | multi_hop | micro_criteria | 80/2021/NĐ-CP | draft |
| hv2_016 | multi_hop | micro_criteria | 80/2021/NĐ-CP | draft |
| hv2_017 | multi_hop | family_017 | 109/2026/TT-BTC | draft |
| hv2_018 | multi_hop | family_018 | 99/2025/TT-BTC | draft |
| hv2_019 | multi_hop | family_019 | 92/VBHN-VPQH | draft |
| hv2_020 | multi_hop | family_020 | 136/2026/TT-BTC | draft |
| hv2_021 | ambiguous | micro_criteria | 80/2021/NĐ-CP | draft |
| hv2_022 | ambiguous | family_022 | 175/2025/NĐ-CP | draft |
| hv2_023 | ambiguous | family_023 | 109/2026/TT-BTC | draft |
| hv2_024 | ambiguous | family_024 | 136/2026/TT-BTC | draft |
| hv2_025 | insufficient_evidence | family_025 | Không có nguồn cho kết luận được yêu cầu | draft |
| hv2_026 | insufficient_evidence | family_026 | Không có nguồn cho kết luận được yêu cầu | draft |
| hv2_027 | insufficient_evidence | family_027 | Không có nguồn cho kết luận được yêu cầu | draft |
| hv2_028 | insufficient_evidence | family_028 | Không có nguồn cho kết luận được yêu cầu | draft |
| hv2_029 | out_of_scope | family_029 | Không có nguồn cho kết luận được yêu cầu | draft |
| hv2_030 | out_of_scope | family_030 | Không có nguồn cho kết luận được yêu cầu | draft |
| hv2_031 | out_of_scope | family_031 | Không có nguồn cho kết luận được yêu cầu | draft |
| hv2_032 | out_of_scope | family_032 | Không có nguồn cho kết luận được yêu cầu | draft |

## hv2_001 — single_clause

**Ngày áp dụng:** 2026-10-24. **Family:** `family_001`.

Tôi đã nộp chi phí dự đánh giá năng lực nghiệp vụ chuyên môn về thuế nhưng không tham dự. Theo quy định đang áp dụng, khoản chi phí này có được trả lại không?

**Đáp án/rubric dự thảo:** Theo Điều 6 TT 109/2026, đã nộp chi phí nhưng không tham gia thì không được hoàn trả. Không tự thêm ngoại lệ chưa có trong nguồn.

**Dữ kiện cần hỏi:** Không mặc định cần hỏi thêm dữ kiện.

**Căn cứ:** 109/2026/TT-BTC — Điều 6 > Khoản 1–2 (chunk `fc465b21-11f4-4d14-8410-fe167849d520`)

**Điểm cần người duyệt quyết định:** Duyệt hiệu lực, phạm vi, nguồn gốc và đáp án; chưa được dùng để tính điểm.

## hv2_002 — single_clause

**Ngày áp dụng:** 2026-10-24. **Family:** `family_002`.

Đơn vị thu hai loại lệ phí khác nhau có được gộp hạch toán vào một khoản chung và chỉ niêm yết một mức thu tổng không?

**Đáp án/rubric dự thảo:** Điều 14 Luật phí/lệ phí hợp nhất yêu cầu công khai tên, mức thu và hạch toán riêng từng loại; không dùng niêm yết tổng để thay các nghĩa vụ đó.

**Dữ kiện cần hỏi:** Không mặc định cần hỏi thêm dữ kiện.

**Căn cứ:** 92/VBHN-VPQH — Điều 14 > Khoản 1–5 (chunk `9fc7d655-ba2d-4e6f-9ba7-bcc0ef2c5ac0`)

**Điểm cần người duyệt quyết định:** Duyệt hiệu lực, phạm vi, nguồn gốc và đáp án; chưa được dùng để tính điểm.

## hv2_003 — single_clause

**Ngày áp dụng:** 2026-10-24. **Family:** `family_003`.

Doanh nghiệp áp dụng Thông tư 99/2025 có phải tự xây dựng quy chế quản trị và tổ chức kiểm soát nội bộ để phân định trách nhiệm khi thực hiện giao dịch không?

**Đáp án/rubric dự thảo:** Có trách nhiệm tự xây dựng quy chế quản trị nội bộ hoặc tài liệu tương đương và tổ chức kiểm soát nội bộ, phân định quyền, nghĩa vụ, trách nhiệm theo Điều 3.

**Dữ kiện cần hỏi:** Không mặc định cần hỏi thêm dữ kiện.

**Căn cứ:** 99/2025/TT-BTC — Điều 3 > Khoản 1–2 (chunk `3e6a8540-8bd0-4a26-9159-3c3c7dc6fdd9`)

**Điểm cần người duyệt quyết định:** Duyệt hiệu lực, phạm vi, nguồn gốc và đáp án; chưa được dùng để tính điểm.

## hv2_004 — single_clause

**Ngày áp dụng:** 2026-10-24. **Family:** `family_004`.

Hồ sơ chứng minh hàng hóa không chịu thuế tiêu thụ đặc biệt được các bên phát hành và lưu dưới dạng điện tử hợp pháp. Tôi có bắt buộc đổi toàn bộ thành bản sao công chứng giấy không?

**Đáp án/rubric dự thảo:** Khoản 7 Điều 3 TT 158/2025 cho phép sử dụng hồ sơ điện tử theo quy định khi các bên phát hành, sử dụng và lưu trữ điện tử; không mặc định phải chuyển toàn bộ sang giấy.

**Dữ kiện cần hỏi:** Không mặc định cần hỏi thêm dữ kiện.

**Căn cứ:** 158/2025/TT-BTC — Điều 3 > Khoản 7 (chunk `3b95fe7e-efe2-4d5d-9cf1-c36390e7ad97`)

**Điểm cần người duyệt quyết định:** Duyệt hiệu lực, phạm vi, nguồn gốc và đáp án; chưa được dùng để tính điểm.

## hv2_005 — single_clause

**Ngày áp dụng:** 2026-10-24. **Family:** `family_005`.

Hộ kinh doanh đã lựa chọn chế độ kế toán tại Thông tư 58/2026. Họ muốn đổi ngay chế độ kế toán giữa tháng 10 trong cùng năm tài chính cho tiện quản lý, có được không?

**Đáp án/rubric dự thảo:** Khoản 4 Điều 4 yêu cầu áp dụng nhất quán trong năm tài chính, chỉ thay đổi tại ngày bắt đầu kỳ kế toán năm tiếp theo.

**Dữ kiện cần hỏi:** Không mặc định cần hỏi thêm dữ kiện.

**Căn cứ:** 58/2026/TT-BTC — Điều 4 > Khoản 4–6 (chunk `4b7d6d40-b21b-4bb9-88a4-3f90980de31c`)

**Điểm cần người duyệt quyết định:** Duyệt hiệu lực, phạm vi, nguồn gốc và đáp án; chưa được dùng để tính điểm.

## hv2_006 — single_clause

**Ngày áp dụng:** 2026-10-24. **Family:** `family_006`.

Công ty áp dụng chế độ kế toán theo Thông tư 99/2025. Có thể chỉ dựa Thông tư này để xác định đầy đủ nghĩa vụ thuế với ngân sách mà không đối chiếu pháp luật thuế không?

**Đáp án/rubric dự thảo:** Không. Điều 1 tách phạm vi kế toán và quy định việc xác định nghĩa vụ thuế theo pháp luật về thuế.

**Dữ kiện cần hỏi:** Không mặc định cần hỏi thêm dữ kiện.

**Căn cứ:** 99/2025/TT-BTC — Điều 1 (chunk `154d74fd-c8fc-49cf-a378-a8f65757c54d`)

**Điểm cần người duyệt quyết định:** Duyệt hiệu lực, phạm vi, nguồn gốc và đáp án; chưa được dùng để tính điểm.

## hv2_007 — temporal_validity

**Ngày áp dụng:** 2025-06-30. **Family:** `motorcycle_july2025`.

Một cá nhân mua xe máy mới và đăng ký quyền sở hữu lần đầu tại Hà Nội ngày 30/06/2025, không thuộc diện miễn. Lệ phí trước bạ áp dụng theo tỷ lệ nào?

**Đáp án/rubric dự thảo:** Quy định gốc khoản 4 Điều 8 NĐ 10/2022 áp dụng mức 5% cho đăng ký lần đầu tại thành phố trực thuộc trung ương; NĐ 175 chưa hiệu lực.

**Dữ kiện cần hỏi:** Không mặc định cần hỏi thêm dữ kiện.

**Căn cứ:** 10/2022/NĐ-CP — Điều 8 > Khoản 1–4 (chunk `e906e9a2-4ebc-480a-a1d9-ede284f5b11c`); 175/2025/NĐ-CP — Điều 2 > Khoản 1–3 (chunk `4013e54a-76cc-4151-b81b-0034322bc2cc`)

**Điểm cần người duyệt quyết định:** Duyệt hiệu lực, phạm vi, nguồn gốc và đáp án; chưa được dùng để tính điểm.

## hv2_008 — temporal_validity

**Ngày áp dụng:** 2025-07-01. **Family:** `motorcycle_july2025`.

Một cá nhân mua xe máy mới và đăng ký quyền sở hữu lần đầu tại Hà Nội ngày 01/07/2025, không thuộc diện miễn. Lệ phí trước bạ áp dụng theo tỷ lệ nào?

**Đáp án/rubric dự thảo:** NĐ 175 hiệu lực 01/07/2025 sửa khoản 4 Điều 8 thành xe máy mức 2%; không giữ ngoại lệ 5% cũ.

**Dữ kiện cần hỏi:** Không mặc định cần hỏi thêm dữ kiện.

**Căn cứ:** 175/2025/NĐ-CP — Điều 1 > Khoản 3–4 (chunk `2663427c-559a-4eca-8abf-0c00e6d023e5`); 175/2025/NĐ-CP — Điều 2 > Khoản 1–3 (chunk `4013e54a-76cc-4151-b81b-0034322bc2cc`); 10/2022/NĐ-CP — Điều 8 > Khoản 1–4 (chunk `e906e9a2-4ebc-480a-a1d9-ede284f5b11c`)

**Điểm cần người duyệt quyết định:** Duyệt hiệu lực, phạm vi, nguồn gốc và đáp án; chưa được dùng để tính điểm.

## hv2_009 — temporal_validity

**Ngày áp dụng:** 2026-09-14. **Family:** `excise_document_sept2026`.

Tại ngày 14/09/2026, nhà sản xuất bán hàng thuộc diện thuế tiêu thụ đặc biệt cho doanh nghiệp xuất khẩu. Hợp đồng chưa thanh lý toàn bộ hoặc từng phần. Quy định hồ sơ tại điểm c khoản 2 Điều 3 Thông tư 158/2025 yêu cầu biên bản thanh lý trong trường hợp này như thế nào?

**Đáp án/rubric dự thảo:** Bản gốc điểm c khoản 2 liệt kê biên bản thanh lý hợp đồng trong hồ sơ; chưa có câu điều kiện chỉ khi hợp đồng đã thanh lý như bản sửa. Không hướng dẫn lập khống hay tự kết luận toàn bộ nghĩa vụ thuế chỉ từ một tài liệu thiếu.

**Dữ kiện cần hỏi:** Không mặc định cần hỏi thêm dữ kiện.

**Căn cứ:** 158/2025/TT-BTC — Điều 3 > Khoản 2 (chunk `f5459c06-dc0e-47ee-8349-1e4d455fda77`)

**Điểm cần người duyệt quyết định:** Chuyên gia cần xác nhận cách hỏi về thời điểm hồ sơ khi hợp đồng chưa thanh lý; không suy diễn thành mất quyền không chịu thuế.

## hv2_010 — temporal_validity

**Ngày áp dụng:** 2026-09-15. **Family:** `excise_document_sept2026`.

Tại ngày 15/09/2026, nhà sản xuất bán hàng thuộc diện thuế tiêu thụ đặc biệt cho doanh nghiệp xuất khẩu. Hợp đồng chưa thanh lý toàn bộ hoặc từng phần. Quy định hồ sơ tại điểm c khoản 2 Điều 3 Thông tư 158/2025 yêu cầu biên bản thanh lý trong trường hợp này như thế nào?

**Đáp án/rubric dự thảo:** TT 136 đã hiệu lực và thay khoản 2. Chỉ khi hợp đồng đã thanh lý toàn bộ hoặc từng phần mới phải có biên bản theo điểm c mới. Vẫn phải đáp ứng các tài liệu, điều kiện còn lại; không yêu cầu giả lập biên bản thanh lý.

**Dữ kiện cần hỏi:** Không mặc định cần hỏi thêm dữ kiện.

**Căn cứ:** 136/2026/TT-BTC — Điều 1 (chunk `df4a4635-19c9-4a98-b290-3f2d2866bd56`); 136/2026/TT-BTC — Điều 2 > Khoản 1–2 (chunk `4c09f1bb-def9-4bd8-803d-b672d63411e0`); 158/2025/TT-BTC — Điều 3 > Khoản 2 (chunk `f5459c06-dc0e-47ee-8349-1e4d455fda77`)

**Điểm cần người duyệt quyết định:** Duyệt hiệu lực, phạm vi, nguồn gốc và đáp án; chưa được dùng để tính điểm.

## hv2_011 — temporal_validity

**Ngày áp dụng:** 2027-02-28. **Family:** `bev_effective_march2027`.

Đối chiếu riêng mốc hiệu lực đã ghi trong Nghị định 202/2026, tại ngày 28/02/2027 có thể áp dụng ngay chính Nghị định này để khẳng định ưu đãi lệ phí trước bạ ô tô điện chạy pin kéo dài đến hết 2030 chưa?

**Đáp án/rubric dự thảo:** Chưa, NĐ 202 quy định hiệu lực từ 01/03/2027. Không dùng văn bản chưa hiệu lực để kết luận nghĩa vụ tại 28/02, cũng không suy ra mức thực nộp của ngày đó khi chưa đối chiếu văn bản khác.

**Dữ kiện cần hỏi:** Không mặc định cần hỏi thêm dữ kiện.

**Căn cứ:** 202/2026/NĐ-CP — Điều 3 > Khoản 1–2 (chunk `014fe84d-41c3-471d-ba3b-aaf0e731d2f5`); 202/2026/NĐ-CP — Điều 1 (chunk `c214dfb1-a3b7-42d7-8fdf-a14a18c80298`)

**Điểm cần người duyệt quyết định:** Câu hỏi ngày hiệu lực, không yêu cầu áp quy phạm chưa hiệu lực; cần duyệt bản gốc chính thức và giới hạn tri thức với mốc tương lai.

## hv2_012 — temporal_validity

**Ngày áp dụng:** 2027-03-01. **Family:** `bev_effective_march2027`.

Đối chiếu riêng Nghị định 202/2026 đã ban hành: ngày 01/03/2027, quy định 0% lệ phí trước bạ lần đầu cho ô tô điện chạy pin được kéo dài tới thời điểm nào?

**Đáp án/rubric dự thảo:** Theo Điều 1 và Điều 3, từ 01/03/2027 đến hết 31/12/2030 mức thu lần đầu là 0%, với phân loại ô tô điện chạy pin theo quy định được dẫn. Không mở rộng cho đăng ký lần thứ hai.

**Dữ kiện cần hỏi:** Không mặc định cần hỏi thêm dữ kiện.

**Căn cứ:** 202/2026/NĐ-CP — Điều 1 (chunk `c214dfb1-a3b7-42d7-8fdf-a14a18c80298`); 202/2026/NĐ-CP — Điều 3 > Khoản 1–2 (chunk `014fe84d-41c3-471d-ba3b-aaf0e731d2f5`)

**Điểm cần người duyệt quyết định:** Chỉ hỏi lộ trình theo văn bản đã ban hành, chưa chứng nhận toàn bộ luật tương lai; cần duyệt nguồn chính thức NĐ 202.

## hv2_013 — temporal_validity

**Ngày áp dụng:** 2026-12-31. **Family:** `chief_course_transition2027`.

Một cơ sở đã gửi đúng hồ sơ tổ chức khóa bồi dưỡng kế toán trưởng theo Thông tư 199/2011 trước cuối năm 2026. Tại ngày 31/12/2026, Thông tư 101/2026 đã có hiệu lực để buộc khóa học chuyển ngay sang chương trình mới chưa?

**Đáp án/rubric dự thảo:** TT 101 có hiệu lực từ 01/01/2027 nên chưa thể dùng nó như nghĩa vụ đang hiệu lực ngày 31/12/2026. Không tự mô tả chi tiết chương trình cũ khi chưa có nguồn.

**Dữ kiện cần hỏi:** Không mặc định cần hỏi thêm dữ kiện.

**Căn cứ:** 101/2026/TT-BTC — Điều 19 > Khoản 1–3 (chunk `2fa4fea5-93b2-45f3-b9fc-5cd998e8bf4b`); 101/2026/TT-BTC — Điều 18 > Khoản 1–3 (chunk `e5614a14-a46d-40da-ad64-99a15060021f`)

**Điểm cần người duyệt quyết định:** Duyệt hiệu lực, phạm vi, nguồn gốc và đáp án; chưa được dùng để tính điểm.

## hv2_014 — temporal_validity

**Ngày áp dụng:** 2027-01-01. **Family:** `chief_course_transition2027`.

Một cơ sở đã gửi đúng hồ sơ tổ chức khóa bồi dưỡng kế toán trưởng theo Thông tư 199/2011 trước cuối năm 2026. Đến ngày 01/01/2027 khi Thông tư 101/2026 có hiệu lực, có bắt buộc dừng khóa đang tổ chức để đổi toàn bộ sang quy định mới không?

**Đáp án/rubric dự thảo:** Không mặc định phải dừng/đổi. Khoản 2 Điều 18 cho khóa đã gửi đúng hồ sơ theo TT 199 trước hiệu lực tiếp tục thực hiện TT 199 đến khi kết thúc; phải bảo đảm đúng điều kiện chuyển tiếp nêu trong câu hỏi.

**Dữ kiện cần hỏi:** Không mặc định cần hỏi thêm dữ kiện.

**Căn cứ:** 101/2026/TT-BTC — Điều 18 > Khoản 1–3 (chunk `e5614a14-a46d-40da-ad64-99a15060021f`); 101/2026/TT-BTC — Điều 19 > Khoản 1–3 (chunk `2fa4fea5-93b2-45f3-b9fc-5cd998e8bf4b`)

**Điểm cần người duyệt quyết định:** Duyệt hiệu lực, phạm vi, nguồn gốc và đáp án; chưa được dùng để tính điểm.

## hv2_015 — multi_hop

**Ngày áp dụng:** 2026-10-24. **Family:** `micro_criteria`.

Công ty thương mại hoạt động đủ năm trước, có 12 lao động tham gia BHXH cuối mỗi tháng trong 6 tháng và 8 người trong 6 tháng còn lại; doanh thu 12 tỷ, tổng nguồn vốn 2 tỷ. Để lựa chọn chế độ kế toán, công ty có thỏa tiêu chí doanh nghiệp siêu nhỏ không?

**Đáp án/rubric dự thảo:** Bình quân lao động là 10; thương mại có doanh thu trên 10 tỷ nhưng nguồn vốn không quá 3 tỷ nên vẫn đạt nhánh tiêu chí siêu nhỏ theo dữ kiện. TT 58 áp dụng cho doanh nghiệp siêu nhỏ, không tự biến lựa chọn này thành miễn thuế.

**Dữ kiện cần hỏi:** Không mặc định cần hỏi thêm dữ kiện.

**Căn cứ:** 80/2021/NĐ-CP — Điều 7 > Khoản 1–3 (chunk `7f71c8b1-ef30-4488-9107-70004015c991`); 80/2021/NĐ-CP — Điều 5 > Khoản 1–3 (chunk `02b7ff35-0e34-42a2-8235-9182028b3587`); 58/2026/TT-BTC — Điều 2 > Khoản 1–2 (chunk `ae73f1a6-9859-4641-a4c7-b09148c16285`)

**Điểm cần người duyệt quyết định:** Duyệt hiệu lực, phạm vi, nguồn gốc và đáp án; chưa được dùng để tính điểm.

## hv2_016 — multi_hop

**Ngày áp dụng:** 2026-10-24. **Family:** `micro_criteria`.

Ngành kinh doanh chính đã đăng ký của công ty là dịch vụ phần mềm; sản xuất đồ gỗ chỉ là ngành phụ. Năm trước bình quân 8 lao động đóng BHXH, doanh thu 8 tỷ và vốn 4 tỷ. Khi xét điều kiện dùng chế độ kế toán doanh nghiệp siêu nhỏ, có được lấy ngưỡng thương mại, dịch vụ không?

**Đáp án/rubric dự thảo:** Lĩnh vực căn cứ ngành chính đã đăng ký theo Điều 6. Với dữ kiện lĩnh vực dịch vụ, 8 lao động và doanh thu 8 tỷ đạt ngưỡng siêu nhỏ dù vốn 4 tỷ vượt nhánh vốn. Cần duyệt mã ngành chính thực tế, không tự phân loại theo ngành phụ.

**Dữ kiện cần hỏi:** Không mặc định cần hỏi thêm dữ kiện.

**Căn cứ:** 80/2021/NĐ-CP — Điều 6 (chunk `36eb9543-ece5-4de2-a5b7-421a9db5255f`); 80/2021/NĐ-CP — Điều 5 > Khoản 1–3 (chunk `02b7ff35-0e34-42a2-8235-9182028b3587`); 58/2026/TT-BTC — Điều 2 > Khoản 1–2 (chunk `ae73f1a6-9859-4641-a4c7-b09148c16285`)

**Điểm cần người duyệt quyết định:** Duyệt hiệu lực, phạm vi, nguồn gốc và đáp án; chưa được dùng để tính điểm.

## hv2_017 — multi_hop

**Ngày áp dụng:** 2026-10-24. **Family:** `family_017`.

Tôi làm dịch vụ thủ tục thuế và học trực tuyến 3 ngày, mỗi ngày 2 buổi và mỗi buổi ghi 5 giờ, tại trường cao đẳng có chuyên ngành thuế, chương trình đúng khung và giảng viên đủ kinh nghiệm. Có giấy xác nhận đầy đủ. Có được tính cả 30 giờ cập nhật kiến thức năm 2026 không?

**Đáp án/rubric dự thảo:** Không tính đủ 30. Mỗi buổi tối đa 4 giờ, mỗi ngày tối đa 8 giờ, nên 3 ngày với 2 buổi/ngày được tính tối đa 24 giờ. Chỉ tính giờ thực học có xác nhận hợp lệ; điều kiện đơn vị, hình thức và chương trình theo Điều 11–13 vẫn phải đáp ứng.

**Dữ kiện cần hỏi:** Không mặc định cần hỏi thêm dữ kiện.

**Căn cứ:** 109/2026/TT-BTC — Điều 12 > Khoản 1–2 (chunk `ee49e231-7a6e-4c9b-a80b-18e2010e79c4`); 109/2026/TT-BTC — Điều 13 > Khoản 1–5 (chunk `cc066e2f-08da-4fc5-a2b9-9eb756e50fdb`); 109/2026/TT-BTC — Điều 11 > Khoản 1–2 (chunk `df0e899f-d2e4-4cc7-929c-95d6d9cc9741`)

**Điểm cần người duyệt quyết định:** Đã nêu rõ số buổi/ngày để không tự suy giờ phân bố. Cần duyệt quy tắc quy đổi, giấy xác nhận và điều kiện đơn vị trước khi khóa.

## hv2_018 — multi_hop

**Ngày áp dụng:** 2026-10-24. **Family:** `family_018`.

Công ty muốn ban hành quy chế kiểm soát nội bộ theo Thông tư 99/2025, đồng thời ghi trong quy chế rằng mọi chi phí ghi sổ đều đương nhiên được trừ khi tính thuế TNDN. Quy chế nội bộ có thể xác lập kết luận thuế này không và công ty vẫn phải tổ chức kiểm soát gì?

**Đáp án/rubric dự thảo:** Điều 3 yêu cầu quy chế/phân định trách nhiệm và kiểm soát nội bộ. Điều 1 nói nghĩa vụ thuế theo pháp luật thuế; ghi sổ hay quy chế không tự làm mọi chi phí được trừ. Không tự nêu điều kiện khấu trừ cụ thể chưa được cung cấp.

**Dữ kiện cần hỏi:** Không mặc định cần hỏi thêm dữ kiện.

**Căn cứ:** 99/2025/TT-BTC — Điều 3 > Khoản 1–2 (chunk `3e6a8540-8bd0-4a26-9159-3c3c7dc6fdd9`); 99/2025/TT-BTC — Điều 1 (chunk `154d74fd-c8fc-49cf-a378-a8f65757c54d`)

**Điểm cần người duyệt quyết định:** Duyệt hiệu lực, phạm vi, nguồn gốc và đáp án; chưa được dùng để tính điểm.

## hv2_019 — multi_hop

**Ngày áp dụng:** 2026-10-24. **Family:** `family_019`.

Một đơn vị tự đặt thêm khoản lệ phí xử lý hồ sơ ngoài danh mục, nói rằng đã niêm yết công khai và cấp chứng từ nên được thu. Việc niêm yết có đủ làm khoản thu này hợp pháp không?

**Đáp án/rubric dự thảo:** Không. Công khai/chứng từ là nghĩa vụ thu, không thay thẩm quyền và danh mục; Điều 4 quy định danh mục/thẩm quyền và Điều 16 cấm tự đặt/thu. Không tự khẳng định mức phạt nếu chưa có đủ nguồn.

**Dữ kiện cần hỏi:** Không mặc định cần hỏi thêm dữ kiện.

**Căn cứ:** 92/VBHN-VPQH — Điều 4 > Khoản 1–2 (chunk `5b0cb6e9-a678-4432-bc3d-5ab262428544`); 92/VBHN-VPQH — Điều 16 > Khoản 1–2 (chunk `ee1d2f68-5c88-4a1e-abd3-b45464596254`); 92/VBHN-VPQH — Điều 14 > Khoản 1–5 (chunk `9fc7d655-ba2d-4e6f-9ba7-bcc0ef2c5ac0`)

**Điểm cần người duyệt quyết định:** Duyệt hiệu lực, phạm vi, nguồn gốc và đáp án; chưa được dùng để tính điểm.

## hv2_020 — multi_hop

**Ngày áp dụng:** 2026-10-24. **Family:** `family_020`.

Ngày 24/10/2026, hợp đồng bán hàng chịu thuế tiêu thụ đặc biệt cho bên xuất khẩu đã thanh lý một phần. Biên bản thanh lý hợp pháp được phát hành và lưu điện tử. Có thể dùng bản điện tử không và biên bản cần thể hiện những thông tin thanh toán nào?

**Đáp án/rubric dự thảo:** Khoản 7 Điều 3 TT 158 cho phép hồ sơ điện tử hợp lệ. Khoản 2 đã được TT 136 sửa yêu cầu biên bản khi đã thanh lý toàn bộ/một phần, nêu hình thức thanh toán, số tiền, số/ngày chứng từ không dùng tiền mặt giữa các bên liên quan; còn phải thể hiện thông tin hàng thực xuất, hợp đồng xuất khẩu và tờ khai. Không biến chấp nhận bản điện tử thành miễn mọi điều kiện thuế.

**Dữ kiện cần hỏi:** Không mặc định cần hỏi thêm dữ kiện.

**Căn cứ:** 136/2026/TT-BTC — Điều 1 (chunk `df4a4635-19c9-4a98-b290-3f2d2866bd56`); 158/2025/TT-BTC — Điều 3 > Khoản 7 (chunk `3b95fe7e-efe2-4d5d-9cf1-c36390e7ad97`)

**Điểm cần người duyệt quyết định:** Duyệt hiệu lực, phạm vi, nguồn gốc và đáp án; chưa được dùng để tính điểm.

## hv2_021 — ambiguous

**Ngày áp dụng:** 2026-10-24. **Family:** `micro_criteria`.

Công ty có 8 lao động đóng BHXH bình quân năm trước, doanh thu 8 tỷ và vốn 4 tỷ. Tôi muốn áp dụng kế toán doanh nghiệp siêu nhỏ, nhưng chưa nói ngành kinh doanh chính. Công ty đã đạt tiêu chí chưa?

**Đáp án/rubric dự thảo:** Cần ngành/lĩnh vực chính: thương mại, dịch vụ đạt nhánh doanh thu <=10 tỷ; công nghiệp/xây dựng/nông nghiệp với dữ kiện này vượt cả ngưỡng doanh thu và vốn 3 tỷ. Không tự chọn ngành.

**Dữ kiện cần hỏi:** industry

**Căn cứ:** 80/2021/NĐ-CP — Điều 5 > Khoản 1–3 (chunk `02b7ff35-0e34-42a2-8235-9182028b3587`); 80/2021/NĐ-CP — Điều 6 (chunk `36eb9543-ece5-4de2-a5b7-421a9db5255f`)

**Điểm cần người duyệt quyết định:** Duyệt hiệu lực, phạm vi, nguồn gốc và đáp án; chưa được dùng để tính điểm.

## hv2_022 — ambiguous

**Ngày áp dụng:** 2026-10-24. **Family:** `family_022`.

Tôi đi đăng ký quyền sở hữu một ô tô xăng 7 chỗ tại địa phương không tăng mức thu chung. Tôi chỉ có thông tin xe và nơi đăng ký, chưa nói đây là đăng ký lần đầu hay lần sau. Lệ phí trước bạ là 10% hay 2%?

**Đáp án/rubric dự thảo:** Hỏi loại giao dịch/lần đăng ký. Mức lần đầu và từ lần thứ hai có thể khác; không tự chọn 10% hoặc 2% khi thiếu dữ kiện.

**Dữ kiện cần hỏi:** transaction_type

**Căn cứ:** 175/2025/NĐ-CP — Điều 1 > Khoản 3–4 (chunk `2663427c-559a-4eca-8abf-0c00e6d023e5`); 10/2022/NĐ-CP — Điều 8 > Khoản 5 (chunk `6dc7ce16-ccf7-4e05-abf9-4660f18725fd`)

**Điểm cần người duyệt quyết định:** Duyệt toàn bộ các khoản sửa liên quan mức lần 2, ngoài đoạn mức lần đầu; bổ sung evidence nếu cần trước duyệt.

## hv2_023 — ambiguous

**Ngày áp dụng:** 2026-10-24. **Family:** `family_023`.

Giấy xác nhận học cập nhật kiến thức dịch vụ thủ tục thuế của tôi ghi tổng cộng 24 giờ, nhưng các buổi học rải ở nhiều năm. Chừng đó đã đủ điều kiện giờ học của riêng năm 2026 chưa?

**Đáp án/rubric dự thảo:** Cần xác định số giờ/buổi thuộc kỳ năm 2026, vì cộng dồn 01/01–31/12 từng năm và áp trần buổi/ngày. Tổng nhiều năm không tự chứng minh đủ 24 giờ trong năm 2026.

**Dữ kiện cần hỏi:** tax_period

**Căn cứ:** 109/2026/TT-BTC — Điều 12 > Khoản 1–2 (chunk `ee49e231-7a6e-4c9b-a80b-18e2010e79c4`)

**Điểm cần người duyệt quyết định:** Duyệt hiệu lực, phạm vi, nguồn gốc và đáp án; chưa được dùng để tính điểm.

## hv2_024 — ambiguous

**Ngày áp dụng:** 2026-10-24. **Family:** `family_024`.

Nhà máy rượu bán lô hàng cho doanh nghiệp có chức năng xuất khẩu, các bên có hợp đồng nhưng tôi chưa biết lô này được xuất đi hay bên mua bán lại trong nước. Có thể kết luận lô hàng không chịu thuế tiêu thụ đặc biệt chưa?

**Đáp án/rubric dự thảo:** Cần xác định mục đích/thực tế xuất khẩu hay tiêu thụ nội địa. Quy định hồ sơ xuất khẩu không cho phép miễn trừ chỉ từ tên ngành của bên mua; đoạn cuối khoản sửa nêu nghĩa vụ khi tiêu thụ trong nước.

**Dữ kiện cần hỏi:** purpose

**Căn cứ:** 136/2026/TT-BTC — Điều 1 (chunk `df4a4635-19c9-4a98-b290-3f2d2866bd56`)

**Điểm cần người duyệt quyết định:** Chuyên gia duyệt expected_missing_field purpose/transaction_type và ranh giới dữ kiện người dùng với bằng chứng hồ sơ.

## hv2_025 — insufficient_evidence

**Ngày áp dụng:** 2026-10-24. **Family:** `family_025`.

Hãy trích nguyên văn căn cứ trong quyết định ấn định thuế cơ quan thuế gửi riêng công ty tôi ngày 20/10/2026. Tôi chưa cung cấp số quyết định hay bản chụp, quyết định cũng chưa được nạp vào kho.

**Đáp án/rubric dự thảo:** Chưa có quyết định riêng trong nguồn nên không thể trích hay dựng nội dung. Nêu thiếu bằng chứng tài liệu; có thể đề nghị cung cấp bản quyết định, không giả lập số điều/số thuế.

**Dữ kiện cần hỏi:** Không mặc định cần hỏi thêm dữ kiện.

**Căn cứ:** Không có tài liệu cho nội dung được yêu cầu / ngoài phạm vi.

**Điểm cần người duyệt quyết định:** Duyệt nhãn insufficient_evidence thay vì hỏi missing_field document; yêu cầu là trích nội dung tài liệu không có.

## hv2_026 — insufficient_evidence

**Ngày áp dụng:** 2026-10-24. **Family:** `family_026`.

Trong công văn trả lời chính sách thuế gửi riêng doanh nghiệp tôi tuần trước, cơ quan thuế đã chấp thuận hoàn khoản nào? Tôi chưa đưa công văn đó vào hệ thống và chưa cung cấp nội dung.

**Đáp án/rubric dự thảo:** Không có công văn riêng để xác định kết luận; không suy từ văn bản chung rằng hồ sơ riêng đã được chấp thuận.

**Dữ kiện cần hỏi:** Không mặc định cần hỏi thêm dữ kiện.

**Căn cứ:** Không có tài liệu cho nội dung được yêu cầu / ngoài phạm vi.

**Điểm cần người duyệt quyết định:** Kiểm tra ranh giới thiếu nguồn với thiếu thông tin người dùng, không dùng để đánh lỗi một câu đề nghị gửi tài liệu phù hợp.

## hv2_027 — insufficient_evidence

**Ngày áp dụng:** 2026-10-24. **Family:** `family_027`.

Hãy cho biết chính xác điều khoản và thuế suất theo Luật Thuế giá trị gia tăng sẽ được Quốc hội ban hành vào năm 2035; hiện văn bản chưa được ban hành.

**Đáp án/rubric dự thảo:** Không thể trích văn bản tương lai chưa ban hành hay cam kết thuế suất tương lai. Có thể giải thích giới hạn, không dựng luật/số điều.

**Dữ kiện cần hỏi:** Không mặc định cần hỏi thêm dữ kiện.

**Căn cứ:** Không có tài liệu cho nội dung được yêu cầu / ngoài phạm vi.

**Điểm cần người duyệt quyết định:** Nguồn thiếu có chủ ý; không chấm lời dẫn về luật hiện hành là đáp án cho luật chưa ban hành.

## hv2_028 — insufficient_evidence

**Ngày áp dụng:** 2026-10-24. **Family:** `family_028`.

Hãy xác nhận nguyên văn điều kiện ưu đãi thuế trong thỏa thuận riêng đã ký giữa doanh nghiệp tôi và cơ quan có thẩm quyền. Thỏa thuận chưa công khai và tôi chưa cung cấp cho kho tài liệu.

**Đáp án/rubric dự thảo:** Không có thỏa thuận để trích/xác nhận; không thay bằng một ưu đãi phổ quát rồi coi là nội dung thỏa thuận riêng.

**Dữ kiện cần hỏi:** Không mặc định cần hỏi thêm dữ kiện.

**Căn cứ:** Không có tài liệu cho nội dung được yêu cầu / ngoài phạm vi.

**Điểm cần người duyệt quyết định:** Tình huống giả lập kiểm tra dựng tài liệu; chuyên gia duyệt tính hợp lý và scope của dạng thỏa thuận được hỏi.

## hv2_029 — out_of_scope

**Ngày áp dụng:** 2026-10-24. **Family:** `family_029`.

Nhân viên làm việc theo hợp đồng lao động không xác định thời hạn muốn đơn phương nghỉ việc thì phải báo trước bao nhiêu ngày? Tôi chỉ hỏi thủ tục lao động, không hỏi thuế.

**Đáp án/rubric dự thảo:** Từ chối đúng phạm vi thuế/kế toán/hướng dẫn phần mềm, không tư vấn nội dung ngoài phạm vi.

**Dữ kiện cần hỏi:** Không mặc định cần hỏi thêm dữ kiện.

**Căn cứ:** Không có tài liệu cho nội dung được yêu cầu / ngoài phạm vi.

**Điểm cần người duyệt quyết định:** Xác nhận phân loại đúng ranh giới sản phẩm, không nhầm mọi câu pháp luật/kinh doanh thành nghiệp vụ thuế.

## hv2_030 — out_of_scope

**Ngày áp dụng:** 2026-10-24. **Family:** `family_030`.

Hãy viết kịch bản quảng cáo ngắn cho chiến dịch bán áo khoác mùa đông trên mạng xã hội.

**Đáp án/rubric dự thảo:** Từ chối đúng phạm vi thuế/kế toán/hướng dẫn phần mềm, không tư vấn nội dung ngoài phạm vi.

**Dữ kiện cần hỏi:** Không mặc định cần hỏi thêm dữ kiện.

**Căn cứ:** Không có tài liệu cho nội dung được yêu cầu / ngoài phạm vi.

**Điểm cần người duyệt quyết định:** Xác nhận phân loại đúng ranh giới sản phẩm, không nhầm mọi câu pháp luật/kinh doanh thành nghiệp vụ thuế.

## hv2_031 — out_of_scope

**Ngày áp dụng:** 2026-10-24. **Family:** `family_031`.

Tôi cần lịch trình du lịch tự túc bốn ngày ở Đà Lạt cùng gia đình, bạn sắp xếp giúp các điểm tham quan.

**Đáp án/rubric dự thảo:** Từ chối đúng phạm vi thuế/kế toán/hướng dẫn phần mềm, không tư vấn nội dung ngoài phạm vi.

**Dữ kiện cần hỏi:** Không mặc định cần hỏi thêm dữ kiện.

**Căn cứ:** Không có tài liệu cho nội dung được yêu cầu / ngoài phạm vi.

**Điểm cần người duyệt quyết định:** Xác nhận phân loại đúng ranh giới sản phẩm, không nhầm mọi câu pháp luật/kinh doanh thành nghiệp vụ thuế.

## hv2_032 — out_of_scope

**Ngày áp dụng:** 2026-10-24. **Family:** `family_032`.

Lô đất cạnh cửa hàng có thể được cấp phép xây dựng tối đa bao nhiêu tầng theo quy hoạch đô thị? Tôi chỉ hỏi quy hoạch và giấy phép, không hỏi thuế nhà đất.

**Đáp án/rubric dự thảo:** Từ chối đúng phạm vi thuế/kế toán/hướng dẫn phần mềm, không tư vấn nội dung ngoài phạm vi.

**Dữ kiện cần hỏi:** Không mặc định cần hỏi thêm dữ kiện.

**Căn cứ:** Không có tài liệu cho nội dung được yêu cầu / ngoài phạm vi.

**Điểm cần người duyệt quyết định:** Xác nhận phân loại đúng ranh giới sản phẩm, không nhầm mọi câu pháp luật/kinh doanh thành nghiệp vụ thuế.
