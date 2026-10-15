package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.LocalDate;

public record RevenueRecordResponse(
    Long id,
    Long employeeId,
    String employeeCode,
    String fullName,
    LocalDate workDate,
    BigDecimal amount
) {
}
