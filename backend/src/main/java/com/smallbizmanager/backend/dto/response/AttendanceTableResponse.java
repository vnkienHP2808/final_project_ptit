package com.smallbizmanager.backend.dto.response;

import java.util.List;

public record AttendanceTableResponse(
        String month,
        int daysInMonth,
        boolean finalized,
        List<AttendanceRowResponse> rows,
        List<String> warnings) {
}
