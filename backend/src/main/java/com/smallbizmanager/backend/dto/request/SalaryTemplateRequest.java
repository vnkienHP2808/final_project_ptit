package com.smallbizmanager.backend.dto.request;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

// Tạo/cập nhật mẫu bảng lương
public record SalaryTemplateRequest(
    @NotNull(message = "Tên mẫu không được để trống")
    @NotBlank(message = "Tên mẫu không được để trống")
    @Size(max = 200, message = "Tên mẫu tối đa 200 ký tự")
    String name,

    @Size(max = 100, message = "Phòng ban tối đa 100 ký tự")
    String department,

    Boolean active,

    @Size(max = 500, message = "Ghi chú tối đa 500 ký tự")
    String note
) {
}
