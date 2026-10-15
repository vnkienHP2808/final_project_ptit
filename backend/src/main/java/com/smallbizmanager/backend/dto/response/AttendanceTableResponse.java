package com.smallbizmanager.backend.dto.response;

import java.util.List;

public record AttendanceTableResponse(
        String month,
        int daysInMonth,
        // true khi tháng đã có bảng lương APPROVED/PAID (khóa, không sửa công)
        boolean locked,
        List<AttendanceRowResponse> rows,
        List<String> warnings) {
}
