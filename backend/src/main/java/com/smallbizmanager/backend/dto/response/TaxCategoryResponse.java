package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.LocalDate;

public record TaxCategoryResponse(
    Long id,
    String name,
    BigDecimal rate,
    LocalDate effectiveFrom,
    LocalDate effectiveTo,
    String description
) {

}
