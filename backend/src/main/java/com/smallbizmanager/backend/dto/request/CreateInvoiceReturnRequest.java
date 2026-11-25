package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;
import java.util.List;

import jakarta.validation.Valid;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record CreateInvoiceReturnRequest(
    @NotNull(message = "Hóa đơn gốc không được để trống")
    Long originalInvoiceId,

    @Size(max = 500, message = "Lý do trả hàng tối đa 500 ký tự")
    String reason,

    @NotNull(message = "Danh sách hàng trả không được để trống")
    @Size(min = 1, message = "Phải có ít nhất 1 sản phẩm trả hàng")
    List<@NotNull(message = "Dòng trả hàng không được để trống") @Valid ReturnItemRequest> items
) {
    public record ReturnItemRequest(
        @NotNull(message = "Item trong hóa đơn gốc không được để trống")
        Long invoiceItemId,

        @NotNull(message = "Số lượng trả không được để trống")
        @DecimalMin(value = "0", inclusive = false, message = "Số lượng trả phải lớn hơn 0")
        BigDecimal quantity
    ) {}
}
