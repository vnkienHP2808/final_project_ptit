package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;
import java.time.LocalDate;

import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record CreateTaxCategoryRequest(
    @NotBlank(message = "Tên mức thuế không được để trống")
    @Size(max = 100, message = "Tên mức thuế tối đa 100 ký tự")
    String name,

    @NotNull(message = "Thuế suất không được để trống")
    @DecimalMin(value = "0", message = "Thuế suất phải nằm trong khoảng 0–100%")
    @DecimalMax(value = "100", message = "Thuế suất phải nằm trong khoảng 0–100%")
    BigDecimal rate,

    @NotNull(message = "Ngày bắt đầu hiệu lực không được để trống")
    LocalDate effectiveFrom,

    LocalDate effectiveTo,

    String description
) {

}
