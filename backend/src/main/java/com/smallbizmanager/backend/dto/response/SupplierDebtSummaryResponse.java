package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;

public record SupplierDebtSummaryResponse(
    Long id,
    String code,
    String name,
    BigDecimal totalDebt,        
    BigDecimal overdueDebt      
) {}