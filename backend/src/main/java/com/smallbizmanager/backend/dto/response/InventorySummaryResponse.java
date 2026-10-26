package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.util.List;

// Tổng giá trị tồn kho (theo giá vốn) + tổng số biến thể sắp hết và top 10 hiển thị.
public record InventorySummaryResponse(
    BigDecimal totalValue,
    long lowStockCount,
    List<LowStockItemResponse> lowStockItems
) {
    public record LowStockItemResponse(
        Long variantId,
        String sku,
        String variantName,
        String productName,
        BigDecimal stock,
        BigDecimal minimumStock
    ) {}
}
