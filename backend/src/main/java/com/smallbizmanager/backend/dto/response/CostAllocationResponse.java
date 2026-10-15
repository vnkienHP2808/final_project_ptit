package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;

public record CostAllocationResponse(
    Long id,
    String department,
    String costObject,
    BigDecimal percent,
    String note
) {
}
