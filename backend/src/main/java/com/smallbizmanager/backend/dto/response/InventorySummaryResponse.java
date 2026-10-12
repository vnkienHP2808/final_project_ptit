package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.util.List;

// Tổng giá trị tồn kho (theo giá vốn) + top sản phẩm sắp hết (tồn <= tồn tối thiểu)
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
