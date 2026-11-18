package com.smallbizmanager.backend.dto.response;

public record CompanyResponse(
    Long id,
    String name,
    String taxCode,
    String address,
    String phone,
    String email,
    String bankBin,
    String bankAccountNo,
    String bankAccountName,
    // true: đủ 3 trường TK để sinh QR 
    boolean bankConfigured,
    // Hồ sơ thuế: UNKNOWN | COMPANY | SOLE_PROPRIETOR | HOUSEHOLD
    String businessType,
    // UNKNOWN | DEDUCTION | DIRECT
    String vatMethod,
    String mainIndustry
) {
}
