package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;

public record PayrollCustomItemResponse(
    Long id,
    Long employeeId,
    String employeeCode,
    String fullName,
    String period,
    Long templateItemId,
    String code,
    String name,
    BigDecimal amount,
    boolean taxable,
    boolean insurable
) {
}
