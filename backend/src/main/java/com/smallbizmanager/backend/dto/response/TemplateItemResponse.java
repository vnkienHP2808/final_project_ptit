package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;

public record TemplateItemResponse(
    Long id,
    Long templateId,
    String code,
    String name,
    BigDecimal defaultAmount,
    boolean taxable,
    boolean insurable
) {
}
