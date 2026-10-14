package com.smallbizmanager.backend.dto.response;

import java.time.LocalDate;

public record AttendanceImportErrorRow(
        int rowNumber,
        String employeeCode,
        LocalDate workDate,
        String message) {
}
