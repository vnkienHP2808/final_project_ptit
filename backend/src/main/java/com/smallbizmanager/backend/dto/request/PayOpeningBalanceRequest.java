package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;
import java.time.LocalDate;

import com.smallbizmanager.backend.enums.PaymentMethod;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record PayOpeningBalanceRequest(
    @NotNull(message = "Số tiền trả không được để trống")
    @DecimalMin(value = "0", inclusive = false, message = "Số tiền trả phải lớn hơn 0")
    BigDecimal amount,

    @NotNull(message = "Hình thức thanh toán không được để trống")
    PaymentMethod paymentMethod,

    LocalDate paymentDate,

    @Size(max = 500, message = "Ghi chú tối đa 500 ký tự")
    String note
) {

}
