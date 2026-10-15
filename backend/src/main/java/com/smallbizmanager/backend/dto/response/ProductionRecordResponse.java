package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.LocalDate;

public record ProductionRecordResponse(
    Long id,
    Long employeeId,
    String employeeCode,
    String fullName,
    LocalDate workDate,
    String itemCode,
    String itemName,
    BigDecimal quantity,
    BigDecimal unitPrice,
    BigDecimal amount
) {
}
