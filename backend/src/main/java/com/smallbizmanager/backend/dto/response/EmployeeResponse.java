package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.LocalDate;

import com.smallbizmanager.backend.enums.CoefficientBase;
import com.smallbizmanager.backend.enums.ContractType;
import com.smallbizmanager.backend.enums.EducationLevel;
import com.smallbizmanager.backend.enums.Gender;
import com.smallbizmanager.backend.enums.PayBasis;
import com.smallbizmanager.backend.enums.Region;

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
    Region region,
    // Cá nhân cư trú (true) hay không cư trú (false) để tính thuế TNCN
    Boolean resident,
    // Hình thức trả lương + đơn giá theo hình thức (null khi ăn lương tháng / lương sản phẩm)
    PayBasis payBasis,
    BigDecimal payRate,
    // Lương chính thức của công việc (đối chiếu 85% khi thử việc)
    BigDecimal officialSalary,
    LocalDate startDate,
    LocalDate endDate,
    BigDecimal baseSalary,
    String insuranceNo,
    String personalTaxCode,
    String bankAccount,
    Integer dependents,

    // Ca làm việc riêng (null = dùng ca mặc định của công ty)
    Long shiftId,
    String shiftName,

    // Link xem/tải hợp đồng lao động (presigned URL, null nếu chưa upload)
    String urlContract,

    EducationLevel educationLevel,
    Boolean manager,
    Boolean specialOt,
    BigDecimal commissionRate,
    BigDecimal revenueTarget,
    BigDecimal insurableAllowance,
    BigDecimal salaryCoefficient,
    CoefficientBase coefficientBase
) {

}
