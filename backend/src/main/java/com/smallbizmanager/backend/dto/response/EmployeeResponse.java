package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.LocalDate;

import com.smallbizmanager.backend.enums.ContractType;
import com.smallbizmanager.backend.enums.Gender;

public record EmployeeResponse(
    Long id,
    String code,
    String fullName,
    LocalDate dob,
    Gender gender,
    String idNumber,
    String address,
    String phone,
    String email,
    String department,
    String position,
    ContractType contractType,
    LocalDate startDate,
    LocalDate endDate,
    BigDecimal baseSalary,
    String insuranceNo,
    LocalDate insuranceJoinDate,
    String personalTaxCode,
    String bankAccount,

    Integer dependentsCount,
    BigDecimal insuranceSalary,

    // Link xem/tải hợp đồng lao động (presigned URL, null nếu chưa upload)
    String urlContract,

    // link ảnh thẻ (presigned URL, null nếu chưa có)
    String photoUrl,

    // Tài khoản người dùng đã liên kết (null nếu chưa có)
    Long userId,

    // Tên đăng nhập của tài khoản đã liên kết (null nếu chưa có)
    String accountUsername
) {

}
