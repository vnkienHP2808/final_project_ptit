package com.smallbizmanager.backend.dto.response;

import java.util.List;

public record AttendanceTableResponse(
        String month,
        int daysInMonth,
        // true khi tháng đã có bảng lương APPROVED/PAID (khóa, không sửa công)
        boolean locked,
        // ngày công chuẩn do người dùng nhập (mặc định 26), làm mẫu số tính lương
        int standardDays,
        List<AttendanceRowResponse> rows,
        List<String> warnings) {
}
