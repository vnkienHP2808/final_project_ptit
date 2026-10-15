package com.smallbizmanager.backend.controller;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.smallbizmanager.backend.dto.request.TerminationBenefitRequest;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.TerminationBenefitResponse;
import com.smallbizmanager.backend.service.TerminationService;

import jakarta.validation.Valid;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// Trợ cấp thôi việc (Đ46) / mất việc (Đ47 BLLĐ)
@RestController
@RequestMapping("/api/termination-benefits")
@PreAuthorize("hasAnyRole('ADMIN', 'OWNER')")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class TerminationController {

    TerminationService terminationService;

    @PostMapping("/calculate")
    public ApiResponse<TerminationBenefitResponse> calculate(
            @Valid @RequestBody TerminationBenefitRequest request) {
        return ApiResponse.<TerminationBenefitResponse>builder()
                .code(200)
                .message("Tính trợ cấp thành công")
                .data(terminationService.calculate(request))
                .build();
    }
}
