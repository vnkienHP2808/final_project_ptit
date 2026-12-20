package com.smallbizmanager.backend.dto.response;

import java.util.List;

import com.smallbizmanager.backend.dto.request.ProductDraft;

// Kết quả đọc file: sản phẩm hợp lệ (đã chuẩn hóa tên thuế, tên nhóm), lỗi theo sản phẩm (xếp theo số dòng), và bảng
// ghép cột (null khi nhận đủ cột theo tên; Đợt 2); extracted: AI đọc file (Đợt 3), FE hiện bảng sửa được
public record ProductImportPreviewResponse(
        List<ProductDraft> products,
        List<ProductImportErrorRow> errorRows,
        int productCount,
        int variantCount,
        int errorCount,
        ProductImportColumnsView columns,
        boolean extracted) {

    public ProductImportPreviewResponse(List<ProductDraft> products, List<ProductImportErrorRow> errorRows,
            int productCount, int variantCount, int errorCount, ProductImportColumnsView columns) {
        this(products, errorRows, productCount, variantCount, errorCount, columns, false);
    }
}
