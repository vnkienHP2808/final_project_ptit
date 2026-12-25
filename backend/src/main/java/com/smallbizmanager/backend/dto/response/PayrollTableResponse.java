package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.util.List;

public record PayrollTableResponse(
        String period,
        int standardDays,
        // true khi đã có dòng APPROVED/PAID (chốt, không tính/sửa nữa)
        boolean locked,
        List<PayrollRowResponse> rows,
        BigDecimal totalNet,
        // ghi chú nghiệp vụ hiện kèm bảng lương (phạm vi tiền làm thêm ban ngày,
        // miễn thuế TNCN khi trả đúng mức luật...)
        List<String> notes) {
}
