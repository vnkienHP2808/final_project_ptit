package com.smallbizmanager.backend.dto.request;

import java.util.List;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public record AttendanceImportConfirmRequest(
        @NotBlank(message = "Vui lòng chọn tháng chấm công") String month,
        @NotNull(message = "Danh sách dòng hợp lệ không được để trống") @Valid List<AttendanceUpsertItem> rows) {
}
