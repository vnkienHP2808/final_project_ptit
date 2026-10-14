package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.util.List;

public record AttendanceRowResponse(
        Long employeeId,
        String employeeCode,
        String fullName,
        List<AttendanceCellResponse> cells,
        BigDecimal totalWork,
        BigDecimal totalOt,
        long leaveDays,
        long absentDays) {
}
