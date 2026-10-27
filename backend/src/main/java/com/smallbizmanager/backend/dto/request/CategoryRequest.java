package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;

import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record CategoryRequest(
    @NotBlank(message = "Tên nhóm sản phẩm không được để trống")
    @Size(max = 100, message = "Tên nhóm sản phẩm tối đa 100 ký tự")
    String name,

    @DecimalMin(value = "0", message = "Chiết khấu tối đa không được âm")
    @DecimalMax(value = "100", message = "Chiết khấu tối đa 100%")
    BigDecimal maxDiscountRate
) {

}