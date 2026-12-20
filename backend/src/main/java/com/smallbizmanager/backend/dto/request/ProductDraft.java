package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;
import java.util.List;

// Một sản phẩm đọc từ file, chưa ghi DB (spec 2026-11-27-product-import §4). Đợt 1 do Java đọc Excel/CSV; các đợt sau
// AI trích từ PDF/ảnh ra cùng định dạng này. Thuế và nhóm hàng ghi bằng tên; Java tra lại id mỗi lần xem trước/xác nhận.
public record ProductDraft(
        String name,
        String description,
        String categoryName,
        String unit,
        String taxName,
        List<VariantDraft> variants) {

    // sku, barcode null = Java tự sinh khi xác nhận; rowNumber là số dòng trong file, dùng để báo lỗi
    public record VariantDraft(
            Integer rowNumber,
            String sku,
            String barcode,
            String variantName,
            BigDecimal costPrice,
            BigDecimal salePrice,
            BigDecimal minimumStock) {
    }
}
