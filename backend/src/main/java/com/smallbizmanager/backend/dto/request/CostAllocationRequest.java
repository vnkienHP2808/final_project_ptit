package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;

import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

// Tỉ lệ phân bổ chi phí lương của phòng cho 1 đối tượng: tổng mỗi phòng không quá 100%
public record CostAllocationRequest(
    @NotNull(message = "Phòng ban không được để trống")
    @NotBlank(message = "Phòng ban không được để trống")
    @Size(max = 100, message = "Phòng ban tối đa 100 ký tự")
    String department,

    @NotNull(message = "Đối tượng tập hợp không được để trống")
    @NotBlank(message = "Đối tượng tập hợp không được để trống")
    @Size(max = 100, message = "Đối tượng tập hợp tối đa 100 ký tự")
    String costObject,

    @NotNull(message = "Tỉ lệ không được để trống")
    @DecimalMin(value = "0", inclusive = false, message = "Tỉ lệ phải lớn hơn 0")
    @DecimalMax(value = "100", message = "Tỉ lệ tối đa 100%")
    BigDecimal percent,

    @Size(max = 500, message = "Ghi chú tối đa 500 ký tự")
    String note
) {
}
