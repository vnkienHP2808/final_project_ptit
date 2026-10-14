package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;

public record SupplierDebtSummaryResponse(
    Long id,
    String code,
    String name,
    // openingBalance + orderDebt
    BigDecimal totalDebt,
    // nợ quá hạn chỉ tính từ phiếu nhập quá due_date (dư đầu kỳ không có hạn trả nên không tính vào đây)
    BigDecimal overdueDebt,

    BigDecimal openingBalance,
    BigDecimal orderDebt
) {}
