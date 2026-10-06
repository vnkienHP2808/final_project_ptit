package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;

import jakarta.validation.Valid;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record ImportProductRequest(
    Long warehouseId,

    @NotNull(message = "Vui lòng chọn nhà cung cấp trước khi lưu")
    Long supplierId,

    LocalDate date,

    @Size(max = 100, message = "Số hóa đơn tối đa 100 ký tự")
    String supplierInvoiceNo,

    @Size(max = 500, message = "Ghi chú tối đa 500 ký tự")
    String note,

    // true = lưu nháp ( không cập nhật tồn kho/công nợ)
    Boolean draft,

    //ít nhất 1 dòng
    @NotEmpty(message = "Phiếu phải có ít nhất 1 sản phẩm")
    List<@Valid Item> items
) {
    //chọn biến thể, số lượng, đơn giá nhập, thuế chọn từ dropdown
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
