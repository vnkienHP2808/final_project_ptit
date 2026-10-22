package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;
import java.time.LocalDate;

import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Size;


public record UpdateTaxCategoryRequest(
    @Size(max = 100, message = "Tên mức thuế tối đa 100 ký tự")
    String name,

    @DecimalMin(value = "0", message = "Thuế suất không được âm")
    @DecimalMax(value = "100", message = "Thuế suất tối đa 100%")
    BigDecimal rate,

    LocalDate effectiveFrom,

    LocalDate effectiveTo,

    @Size(max = 500, message = "Mô tả tối đa 500 ký tự")
    String description
) {}
