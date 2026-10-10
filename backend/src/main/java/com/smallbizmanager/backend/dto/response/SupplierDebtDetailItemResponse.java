package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.LocalDate;

public record SupplierDebtDetailItemResponse(
    Long id,
    String code,
    LocalDate date,
    LocalDate dueDate,
    BigDecimal totalAmount,      
    BigDecimal paidAmount,      
    BigDecimal remainingAmount   
) {}