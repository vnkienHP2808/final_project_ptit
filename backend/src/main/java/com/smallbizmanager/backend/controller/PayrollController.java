package com.smallbizmanager.backend.controller;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import com.smallbizmanager.backend.dto.request.PayrollUpdateRequest;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.PayrollRowResponse;
import com.smallbizmanager.backend.dto.response.PayrollTableResponse;
import com.smallbizmanager.backend.service.PayrollService;

import jakarta.validation.Valid;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

@RestController
@RequestMapping("/api/payrolls")
@PreAuthorize("hasAnyRole('OWNER', 'ACCOUNTANT')")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
@Validated
public class PayrollController {

    PayrollService payrollService;

    @GetMapping("")
    public ApiResponse<PayrollTableResponse> getTable(
            @RequestParam(name = "month", required = false) String month) {
        return ApiResponse.<PayrollTableResponse>builder()
                .code(200)
                .message("Lấy bảng lương thành công")
                .data(payrollService.getTable(month))
                .build();
    }

    @PostMapping("/calculate")
    public ApiResponse<PayrollTableResponse> calculate(
            @RequestParam(name = "month", required = false) String month) {
        return ApiResponse.<PayrollTableResponse>builder()
                .code(200)
                .message("Tính lương thành công")
                .data(payrollService.calculate(month))
                .build();
    }

    @PutMapping("/{id}")
    public ApiResponse<PayrollRowResponse> updateRow(
            @PathVariable(name = "id") Long id,
            @Valid @RequestBody PayrollUpdateRequest request) {
        return ApiResponse.<PayrollRowResponse>builder()
                .code(200)
                .message("Cập nhật dòng lương thành công")
                .data(payrollService.updateRow(id, request))
                .build();
    }

    @PostMapping("/approve")
    public ApiResponse<PayrollTableResponse> approve(
            @RequestParam(name = "month", required = false) String month) {
        return ApiResponse.<PayrollTableResponse>builder()
                .code(200)
                .message("Duyệt bảng lương thành công")
                .data(payrollService.approve(month))
                .build();
    }

    @PostMapping("/pay")
    public ApiResponse<PayrollTableResponse> markPaid(
            @RequestParam(name = "month", required = false) String month) {
        return ApiResponse.<PayrollTableResponse>builder()
                .code(200)
                .message("Xác nhận chi lương thành công")
                .data(payrollService.markPaid(month))
                .build();
    }
}
