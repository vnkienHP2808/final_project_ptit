package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;
import java.util.List;

import jakarta.validation.Valid;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;

public record UpdateStocktakeItemsRequest(
    @NotEmpty(message = "Phiếu phải có ít nhất 1 sản phẩm")
    List<@Valid Item> items
) {
    public record Item(
        @NotNull(message = "Biến thể sản phẩm không được để trống")
        Long variantId,

        // null = bỏ qua (0 nhập)
        @DecimalMin(value = "0", message = "Số lượng thực tế không hợp lệ")
        BigDecimal actualQuantity
    ) {}
}
