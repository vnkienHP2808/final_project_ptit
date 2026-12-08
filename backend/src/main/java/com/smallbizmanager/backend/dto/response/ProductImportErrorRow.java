package com.smallbizmanager.backend.dto.response;

import java.util.List;

import com.smallbizmanager.backend.dto.request.ProductDraft;

// Một sản phẩm không nhập được: các dòng của nó trong file, tên (null khi dòng thiếu tên), lý do, và bản nháp đã kiểm
// (Đợt 3: FE cho sửa rồi kiểm lại; null khi lỗi xảy ra trước khi có bản nháp, vd cùng tên khác đơn vị tính)
public record ProductImportErrorRow(List<Integer> rowNumbers, String productName, String message, ProductDraft draft) {

    public ProductImportErrorRow(List<Integer> rowNumbers, String productName, String message) {
        this(rowNumbers, productName, message, null);
    }
}
