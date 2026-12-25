package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.util.List;

// Dashboard chỉ còn công nợ phải trả nhà cung cấp vì hệ thống bán hàng thu tiền ngay.
// Phải trả = dư đầu kỳ NCC + phiếu nhập COMPLETED còn nợ.
public record DebtSummaryResponse(
    BigDecimal totalPayable,
    long payableCount,
    BigDecimal payableOverdue,
    long supplierCount,
    // Top nhà cung cấp còn nợ, kèm nợ đầu kỳ / phát sinh / cuối kỳ để đối chiếu.
    List<SupplierDebtSummaryResponse> topSuppliers
) {}
