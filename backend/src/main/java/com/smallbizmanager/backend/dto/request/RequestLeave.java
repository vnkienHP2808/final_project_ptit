package com.smallbizmanager.backend.dto.request;

import java.time.LocalDate;

import com.smallbizmanager.backend.enums.LeaveType;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public record RequestLeave(
    @NotNull(message = "Loại yêu cầu nghỉ không được trống")
    LeaveType leaveType,

    @NotNull(message = "Ngày bắt đầu nghỉ không được trống")
    LocalDate starDate,

    @NotNull(message = "Ngày kết thúc nghỉ không được trống")
    LocalDate endDate,

    @NotBlank(message = "Yêu cầu phải có lý do nghỉ chính đáng")
    String reason
) {

}
