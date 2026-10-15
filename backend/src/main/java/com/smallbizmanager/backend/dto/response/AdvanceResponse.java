package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;

public record AdvanceResponse(
    Long id,
    Long employeeId,
    String employeeCode,
    String fullName,
    String period,
    BigDecimal amount,
    String note
) {
}
