package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;

import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotNull;

public record TaxBracketRequest(

        @NotNull(message = "Giới hạn dưới của bậc thuế không được để trống")
        @DecimalMin(value = "0", message = "Giới hạn dưới không được âm")
        BigDecimal lowerBound,

        @DecimalMin(value = "0", message = "Giới hạn trên không được âm")
        BigDecimal upperBound,

        @NotNull(message = "Thuế suất không được để trống")
        @DecimalMin(value = "0", message = "Thuế suất không được âm")
        @DecimalMax(value = "1", message = "Thuế suất phải nằm trong khoảng 0–1")
        BigDecimal rate
) {
}
