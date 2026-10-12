package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;

// Tổng phải thu (hóa đơn SALE đã COMPLETED chưa trả hết) + tổng phải trả (dư đầu kỳ NCC + phiếu nhập COMPLETED chưa trả hết)
public record DebtSummaryResponse(
    BigDecimal totalReceivable,
    long receivableCount,
    BigDecimal totalPayable,
    long payableCount,
    BigDecimal payableOverdue
) {}
