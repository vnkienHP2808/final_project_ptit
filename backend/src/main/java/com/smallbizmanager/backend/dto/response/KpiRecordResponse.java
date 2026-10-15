package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;

public record KpiRecordResponse(
    Long id,
    Long employeeId,
    String employeeCode,
    String fullName,
    String period,
    BigDecimal score,
    BigDecimal amount,
    String note
) {
}
