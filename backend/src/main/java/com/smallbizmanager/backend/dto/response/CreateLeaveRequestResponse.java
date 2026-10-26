package com.smallbizmanager.backend.dto.response;

import java.time.Instant;
import java.time.LocalDate;

import com.smallbizmanager.backend.enums.Gender;
import com.smallbizmanager.backend.enums.LeaveStatus;
import com.smallbizmanager.backend.enums.LeaveType;

public record CreateLeaveRequestResponse(
    Long id,
    LeaveType leaveType,
    LocalDate startDate,
    LocalDate endDate,
    String reason,
    LeaveStatus status,
    // lý do từ chối, chỉ có khi đơn đã bị từ chối
    String rejectReason,
    Instant createdAt,
    // username tài khoản bấm gửi đơn
    String requestedBy,
    EmployeeRecord employee
) {
    public record  EmployeeRecord(
        Long id,
        String code,
        String fullName,
        Gender gender,
        LocalDate dob,
        String phone,
        String email,
        String department,
        String position
    ) {
    }
}
