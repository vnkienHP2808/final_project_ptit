package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;

// Nhóm sản phẩm dùng cho bộ lọc và form tạo/sửa sản phẩm ở FE
public record CategoryResponse(
    Long id,
    String name,
    BigDecimal maxDiscountRate
) {
}
