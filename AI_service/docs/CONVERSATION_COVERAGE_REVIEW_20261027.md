# Kiểm tra độ đầy đủ hội thoại — 27/10/2026

Đính chính sau chẩn đoán: lỗi guard gom nhiều quote theo cùng nhãn đã được tái hiện; không thể quy toàn bộ ca T3 cho model chọn nhầm đối tượng. Xem [nguyên nhân và kế hoạch sửa](CONVERSATION_ROOT_CAUSE_PLAN_20261027.md) cùng artifact tái hiện offline.

## Thay đổi

- Rewrite v16 bổ sung `request_parts`: từng vế người dùng yêu cầu, trích nguyên văn và kiểm tra nguồn gốc. Câu ghép phải tách nghiệp vụ, không chỉ phân loại chung thành procedure/explanation.
- Với summary, các phần phải có nguồn từ từng lượt người dùng đã chọn; không được chọn nhiều lượt rồi chỉ trả một mục chung “tóm tắt”. Không cho trích lời trợ lý làm yêu cầu người dùng.
- Generator/checker nhận các phần và nội dung câu hỏi của các lượt liên quan, thay vì chỉ có ID lượt.
- Checker hiện tại trả `request_checks`: answered/missing/source_missing. Schema bắt buộc kiểm tra từng phần đã chọn, không gộp/bỏ phần; ý missing phải có quote nguồn thật, answered phải trỏ claim ID thật. Đây là kiểm tra cấu trúc/provenance; đánh giá đúng ngữ nghĩa vẫn do model và cần đo thực tế.
- Chỉ thử sửa một lần trong ngân sách hiện có khi bỏ sót phần có nguồn. Không gọi thêm một model riêng. Phần thiếu nguồn/không sửa được xuất hiện trong caveats, hạ confidence và chuyển chuyên gia.
- Nếu validation loại nhận định trước/sau kiểm tra độ đầy đủ, phản hồi nêu rằng chưa xác minh đủ các phần yêu cầu. Không coi kết quả của bản nháp là bằng chứng đáp án rút gọn đầy đủ.
- Giữ riêng chủ thể/sự kiện của quy định trong chỉ dẫn: mở thêm khác chuyển địa chỉ; địa điểm không tự là doanh nghiệp/đơn vị kế toán mới.

## Kiểm thử

- Toàn bộ unit: 903 passed in 41.52s trước bổ sung kiểm tra phạm vi summary cuối cùng.
- Sau chỉnh sửa cuối: 67 passed in 4.16s cho coverage, memory, statement grounding và graph, gồm phản hồi chưa kiểm tra coverage/bị loại nhận định. Không cộng hai số vì trùng kiểm thử.
- Ruff các file thay đổi qua. Không sửa Java backend, không nạp/chunk lại corpus.
- BE local đã restart bản cuối; `/ready` xác nhận ready, local_model_warmed=true. Ràng buộc summary cuối cùng đã kiểm thử offline, chưa chạy thêm lượt model thật.

## Các lượt model thật — không tính answered là đạt chất lượng

Replay lịch sử baseline vào session mới, chỉ gọi lượt đích. Không chạy lại trọn bộ hội thoại.

| Artifact trong verification/ | Chi phí USD | Nhận xét |
|---|---:|---|
| CONVERSATION_COVERAGE_T3_20261027.json | 0.037743418 | Bộ chấm gộp cả câu; bỏ kê khai nhưng đánh answered. Không đạt. |
| CONVERSATION_COVERAGE_T10_20261027.json | 0.023041600 | Tổng kết chỉ sổ sách; áp dụng quy định doanh nghiệp mới cho địa điểm. Không đạt. |
| CONVERSATION_PARTS_T3_20261027.json | 0.031774470 | Guard phát hiện dùng nguồn hộ kinh doanh cho doanh nghiệp; đáp án bị rút gọn, chưa hữu ích. Không đạt. |
| CONVERSATION_PARTS_T10_20261027.json | 0.050434188 | Chọn đúng 3 lượt đầu, nhưng phần yêu cầu vẫn quá chung; đưa quy định chuyển địa chỉ/hóa đơn cũ vào tổng kết. Không đạt. |

Tổng bốn lượt trên: **0.142993676 USD**. Giữ nguyên artifact cả các lượt lỗi. Những lượt này thúc đẩy ràng buộc summary và thông báo sau khi loại ý, không phải bằng chứng rằng các thay đổi cuối đã giải quyết toàn bộ lỗi nội dung.

## Giới hạn còn lại

Tách phần theo model vẫn có thể sai ngữ nghĩa. Citation khớp không đủ chứng minh áp dụng đúng sự kiện; còn phải đánh giá chất lượng nguồn truy xuất, điều kiện áp dụng và metadata hiệu lực. Câu hóa đơn/kê khai chưa được chứng minh đạt; không công bố tỷ lệ đúng toàn chatbot từ những lượt này.

Dòng công thức mất ngoặc vẫn được cách ly ở runtime như báo cáo CONVERSATION_MEMORY_COMPLETION_20261027.md. Chưa sửa DB hoặc tạo phiên bản dữ liệu phục hồi; không tự thay quote để làm bài test qua.
