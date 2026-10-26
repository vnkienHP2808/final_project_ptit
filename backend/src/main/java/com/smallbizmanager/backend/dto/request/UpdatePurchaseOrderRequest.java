package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;

import jakarta.validation.Valid;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

// chỉ cho phiếu DRAFT, null = không thay đổi
public record UpdatePurchaseOrderRequest(
    Long warehouseId,
    Long supplierId,
    LocalDate date,

    @Size(max = 100, message = "Số hóa đơn tối đa 100 ký tự") 
    String supplierInvoiceNo,

    @Size(max = 500, message = "Ghi chú tối đa 500 ký tự") 
    String note,
    List<@Valid Item> items
) {
    public record Item(
        @NotNull(message = "Biến thể sản phẩm không được để trống")
        Long variantId,

        @NotNull(message = "Số lượng không được để trống")
        @DecimalMin(value = "0", inclusive = false, message = "Số lượng phải lớn hơn 0")
        BigDecimal quantity,

        @NotNull(message = "Đơn giá nhập không được để trống")
        @DecimalMin(value = "0", message = "Đơn giá không hợp lệ")
        BigDecimal unitCost,

        @NotNull(message = "Thuế GTGT không được để trống")
        Long taxCategoryId
    ) {}
}
