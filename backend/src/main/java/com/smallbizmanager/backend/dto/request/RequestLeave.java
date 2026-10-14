package com.smallbizmanager.backend.dto.request;

import java.time.LocalDate;

import com.smallbizmanager.backend.enums.LeaveType;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record RequestLeave(
    @NotNull(message = "Loại yêu cầu nghỉ không được trống")
    LeaveType leaveType,

    @NotNull(message = "Ngày bắt đầu nghỉ không được trống")
    LocalDate startDate,

    @NotNull(message = "Ngày kết thúc nghỉ không được trống")
    LocalDate endDate,

    @NotBlank(message = "Yêu cầu phải có lý do nghỉ chính đáng")
    @Size(max = 500, message = "Lý do không được quá 500 ký tự")
    String reason
) {

}
