package com.smallbizmanager.backend.controller;

import java.util.List;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import com.smallbizmanager.backend.dto.request.SeverancePaymentRequest;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.SeverancePaymentResponse;
import com.smallbizmanager.backend.service.SeverancePaymentService;

import jakarta.validation.Valid;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// Sổ chi trợ cấp thôi/mất việc (lần sau trừ thời gian đã hưởng)
@RestController
@RequestMapping("/api/severance-payments")
@PreAuthorize("hasAnyRole('ADMIN', 'OWNER')")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class SeverancePaymentController {

    SeverancePaymentService severancePaymentService;

    @PostMapping("")
    public ApiResponse<SeverancePaymentResponse> create(
            @Valid @RequestBody SeverancePaymentRequest request) {
        return ApiResponse.<SeverancePaymentResponse>builder()
                .code(200)
                .message("Lưu lần chi trợ cấp thành công")
                .data(severancePaymentService.create(request))
                .build();
    }

    @GetMapping("")
    public ApiResponse<List<SeverancePaymentResponse>> listByEmployee(@RequestParam Long employeeId) {
        return ApiResponse.<List<SeverancePaymentResponse>>builder()
                .code(200)
                .message("Lấy sổ chi trợ cấp thành công")
                .data(severancePaymentService.listByEmployee(employeeId))
                .build();
    }

    @DeleteMapping("/{id}")
    public ApiResponse<Void> delete(@PathVariable Long id) {
        severancePaymentService.delete(id);
        return ApiResponse.<Void>builder()
                .code(200)
                .message("Xóa lần chi trợ cấp thành công")
                .build();
    }
}
