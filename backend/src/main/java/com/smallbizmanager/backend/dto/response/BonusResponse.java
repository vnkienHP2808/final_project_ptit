package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;

import com.smallbizmanager.backend.enums.BonusType;

public record BonusResponse(
    Long id,
    Long employeeId,
    String employeeCode,
    String fullName,
    String period,
    BonusType bonusType,
    BigDecimal amount,
    String note
) {
}
