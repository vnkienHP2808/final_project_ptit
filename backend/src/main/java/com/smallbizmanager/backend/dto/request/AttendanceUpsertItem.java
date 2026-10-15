package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;
import java.time.LocalDate;

public record AttendanceUpsertItem(
        String employeeCode,
        LocalDate workDate,
        BigDecimal workAmount,
        BigDecimal otHours,
        String status) {
}
