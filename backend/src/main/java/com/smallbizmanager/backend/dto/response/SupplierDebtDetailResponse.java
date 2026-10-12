package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.util.List;

// chi tiết công nợ: dư đầu kỳ + từng phiếu nhập còn nợ 
// totalDebt = openingBalance + tổng remainingAmount các item
public record SupplierDebtDetailResponse(
    BigDecimal openingBalance,
    List<SupplierDebtDetailItemResponse> items,
    BigDecimal totalDebt
) {}
