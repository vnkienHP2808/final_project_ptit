package com.smallbizmanager.backend.dto.request;

import java.util.List;

import jakarta.validation.constraints.NotEmpty;

// Danh sách sản phẩm người dùng xác nhận (lấy từ bước xem trước). Không @Valid từng phần tử: ProductDraftChecker kiểm
// và trả lỗi theo từng sản phẩm, thay vì làm hỏng cả yêu cầu vì một sản phẩm.
public record ProductImportConfirmRequest(
        @NotEmpty(message = "Danh sách sản phẩm không được để trống")
        List<ProductDraft> products) {
}
