package com.smallbizmanager.backend.controller;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.smallbizmanager.backend.dto.request.UpdateBankAccountRequest;
import com.smallbizmanager.backend.dto.request.UpdateCompanyRequest;
import com.smallbizmanager.backend.dto.request.UpdateTaxProfileRequest;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.CompanyResponse;
import com.smallbizmanager.backend.service.CompanyService;

import jakarta.validation.Valid;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

@RestController
@RequestMapping("/api/company")
@PreAuthorize("hasAnyRole('ADMIN', 'OWNER')")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
@Validated 
public class CompanyController {

    CompanyService companyService;

    @GetMapping("")
    public ApiResponse<CompanyResponse> getCompany() {
        return ApiResponse.<CompanyResponse>builder()
                        .code(200)
                        .message("Lấy hồ sơ công ty thành công")
                        .data(companyService.getCompany())
                        .build();
    }

    @PutMapping("/{id}")
    public ApiResponse<CompanyResponse> updateCompany(
        @PathVariable(name = "id") Long id,
        @Valid @RequestBody UpdateCompanyRequest request
    ){
        return ApiResponse.<CompanyResponse>builder()
                        .code(200)
                        .message("Cập nhật thông tin doanh nghiệp thành công")
                        .data(companyService.updateCompanyInfo(id, request))
                        .build();
    }

    @PutMapping("/{id}/tax-profile")
    public ApiResponse<CompanyResponse> updateTaxProfile(
        @PathVariable(name = "id") Long id,
        @Valid @RequestBody UpdateTaxProfileRequest request
    ){
        return ApiResponse.<CompanyResponse>builder()
                        .code(200)
                        .message("Cập nhật thông tin thuế thành công")
                        .data(companyService.updateTaxProfile(id, request))
                        .build();
    }

    @PutMapping("/{id}/bank-account")
    public ApiResponse<CompanyResponse> updateBankAccount(
        @PathVariable(name = "id") Long id,
        @Valid @RequestBody UpdateBankAccountRequest request
    ){
        return ApiResponse.<CompanyResponse>builder()
                        .code(200)
                        .message("Cập nhật tài khoản nhận chuyển khoản thành công")
                        .data(companyService.updateBankAccount(id, request))
                        .build();
    }
}
