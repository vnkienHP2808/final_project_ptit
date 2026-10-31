# Sửa liên kết nguồn trong guard — 27/10/2026

Phần tiếp theo về các task còn lại (truy xuất từng việc, bổ sung nguồn, summary và kiểm thử): [REQUEST_UNIT_PIPELINE_20261027.md](REQUEST_UNIT_PIPELINE_20261027.md).

## Kết quả

Guard kiểm tra đúng citation index của từng nhận định thay vì lấy quote cuối cùng theo nhãn C#. Một đoạn có nhiều quote không còn làm ghi đè bằng chứng của nhận định khác. Bản vá xử lý lỗi liên kết nguồn, chưa chứng minh toàn bộ câu hỏi hóa đơn/kê khai hoặc hội thoại tổng kết đã đạt chất lượng.

- Resolver chung `domain/evidence.py` dùng `evidence_bindings` cho từng claim/caveat. Binding sai được báo lỗi xác minh, không chuyển sang quote khác cùng nhãn. Legacy không có binding giữ toàn bộ quote phù hợp nhãn; không chọn quote cuối. Legacy thiếu nhãn inline vẫn kiểm tra bảo thủ tất cả citation, không suy ra liên kết chính xác.
- Guard đối tượng, guard phạm vi sắc thuế, guard phủ định và kiểm tra thành phần doanh thu dùng cùng resolver.
- Evidence cards của checker và JEV giữ quote riêng từng nhận định. JEV nhận hướng dẫn không mượn quote của nhận định khác để hỗ trợ claim.
- Validate đầu và kiểm tra đáp án rút gọn đều chặn binding sai. Pruning tiếp tục giữ và đánh lại citation index.
- Generator ghi `answer_evidence_binding` cho từng claim/caveat: attempt, ID, nguyên văn nhận định, citation index/label và hash quote. Các event này ghi trực tiếp, không qua hàm cắt excerpt của phản hồi provider; hash source đã được ghi ở retrieval. Nhờ đó có thể đối chiếu các lượt sau mà không suy lại liên kết từ câu trả lời công khai.

## Đối chiếu offline

Artifact trước sửa: `verification/CONVERSATION_ROOT_CAUSE_20261027.json`.
Artifact sau sửa: `verification/APPLICABILITY_BINDING_FIX_REPRO_20261027.json`.

| Ca kiểm tra | Trước | Sau |
|---|---|---|
| Quote doanh nghiệp được gắn; thêm quote hộ không được gắn ở cuối | Báo sai đối tượng | Không báo lỗi đối tượng |
| Đảo citation, giữ nguyên liên kết đúng | Kết quả phụ thuộc thứ tự | Kết quả giữ nguyên |
| Claim doanh nghiệp thật sự gắn quote hộ, quote doanh nghiệp ở cuối | Bỏ lọt | Phát hiện sai đối tượng |

Audit đã đọc 11 artifact hội thoại; tái dựng được 18 phần đầu bản nháp với statement JSON đầy đủ và hash nguồn trong DB khớp trace. Hai trường hợp thay đổi thuộc **cùng một nhận định đầu câu 3**, ở attempt 0 và attempt 1 của `CONVERSATION_PARTS_T3_20261027.json`:

> Khi bán hàng tại địa điểm mới, doanh nghiệp phải lập hóa đơn điện tử cho từng giao dịch bán hàng hóa, dịch vụ tại chỗ và đảm bảo hóa đơn ghi đúng tên, địa chỉ, mã số thuế của doanh nghiệp theo giấy chứng nhận đăng ký doanh nghiệp.

Statement đã chọn C5/Q4 và C4/Q7. Quote hộ kinh doanh được guard cũ ghi trong kết quả được thêm dưới dạng **unbound** để tái hiện va chạm nhãn. Bản vá không còn báo nhầm đối tượng cho statement này. Đây là tái dựng có chỉ rõ phần bổ sung từ lỗi quan sát được, không phải replay nguyên bản toàn bộ draft.

Trace provider cũ chỉ giữ 500 ký tự, nên không đủ tái dựng các statement phía sau. **Không diễn giải thành 2 câu hỏi được sửa, không suy tỷ lệ đúng từ 18 phần đầu, không kết luận toàn bộ statement đã qua entailment/checker/JEV.** Lượt đối chiếu này không gọi các model; chỉ so sánh guard code trên cùng dữ liệu đã lưu.

Chi tiết: `verification/APPLICABILITY_BINDING_FIX_REPLAY_20261027.json`.
Snapshot code trước sửa: `verification/applicability_before_binding_fix_20261027.py` chỉ phục vụ audit.

Chạy lại:

```powershell
.\.venv\Scripts\python.exe scripts/diagnose_conversation_failures.py
.\.venv\Scripts\python.exe scripts/audit_applicability_binding_fix.py
```

## Kiểm thử và giới hạn

Toàn bộ unit suite: **920 passed in 36.01s** trước bổ sung ca bảo toàn legacy thiếu nhãn. Các kiểm thử mới kiểm tra đổi thứ tự citation, thêm nguồn không liên quan, hai claim cùng nhãn, pruning/remap, binding hỏng, guard scope/polarity và payload JEV. Sau bổ sung cuối, **137 passed in 5.85s** cho các bộ kiểm thử liên quan; không cộng hai số vì trùng kiểm thử. Ruff các file thay đổi qua.

Không có lượt API tính phí hoặc ghi corpus. Chưa chạy lại câu hỏi end-to-end bằng model thật. Công việc truy xuất theo từng đơn vị yêu cầu và sửa nguồn công thức vẫn còn theo kế hoạch `CONVERSATION_ROOT_CAUSE_PLAN_20261027.md`; bản vá guard này không thay đổi kết quả phân loại ý định 22/23.
