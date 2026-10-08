package com.smallbizmanager.backend.dto.request;

import java.time.LocalDate;

import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record CreateStocktakeRequest(

        @NotNull(message = "Kho kiểm kê không được để trống")
        Long warehouseId,

        @NotNull(message = "Ngày kiểm kê không được để trống")
        LocalDate stocktakeDate,

        Long categoryId,

        @Size(max = 500, message = "Ghi chú không được quá 500 ký tự")
        String note
    ) {
}