package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;

import com.smallbizmanager.backend.enums.AllocationMode;
import com.smallbizmanager.backend.enums.PaymentMethod;

import jakarta.validation.Valid;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record CreateSupplierPaymentRequest(
    @NotNull(message = "Nhà cung cấp không được để trống")
    Long supplierId,

    @NotNull(message = "Số tiền trả không được để trống")
    @DecimalMin(value = "0", inclusive = false, message = "Số tiền trả phải lớn hơn 0")
    BigDecimal amount,

    @NotNull(message = "Hình thức thanh toán không được để trống")
    PaymentMethod paymentMethod,

    LocalDate paymentDate,

    @Size(max = 500, message = "Ghi chú tối đa 500 ký tự")
    String note,

    @NotNull(message = "Phương thức phân bổ không được để trống")
    AllocationMode mode,

    List<@Valid AllocationItem> allocations
) {
    public record AllocationItem(
        @NotNull(message = "Phiếu nhập không được để trống")
        Long purchaseOrderId,

        @NotNull(message = "Số tiền phân bổ không được để trống")
        @DecimalMin(value = "0", inclusive = false, message = "Số tiền phân bổ phải lớn hơn 0")
        BigDecimal amount
    ) {}
}
