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

import com.smallbizmanager.backend.dto.request.PaymentVoucherRequest;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.PaymentVoucherResponse;
import com.smallbizmanager.backend.dto.response.PayrollLiabilityResponse;
import com.smallbizmanager.backend.service.PaymentVoucherService;

import jakarta.validation.Valid;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// Phiếu chi trả lương + công nợ kỳ (334 phải trả — đã chi — còn lại)
@RestController
@RequestMapping("/api/payment-vouchers")
@PreAuthorize("hasAnyRole('ADMIN', 'OWNER')")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class PaymentVoucherController {

    PaymentVoucherService paymentVoucherService;

    @PostMapping("")
    public ApiResponse<PaymentVoucherResponse> create(
            @Valid @RequestBody PaymentVoucherRequest request) {
        return ApiResponse.<PaymentVoucherResponse>builder()
                .code(200)
                .message("Lưu phiếu chi thành công")
                .data(paymentVoucherService.create(request))
                .build();
    }

    @GetMapping("")
    public ApiResponse<List<PaymentVoucherResponse>> listByPeriod(@RequestParam String month) {
        return ApiResponse.<List<PaymentVoucherResponse>>builder()
                .code(200)
                .message("Lấy phiếu chi thành công")
                .data(paymentVoucherService.listByPeriod(month))
                .build();
    }

    @GetMapping("/liability")
    public ApiResponse<PayrollLiabilityResponse> liability(@RequestParam String month) {
        return ApiResponse.<PayrollLiabilityResponse>builder()
                .code(200)
                .message("Lấy công nợ lương thành công")
                .data(paymentVoucherService.liability(month))
                .build();
    }

    @DeleteMapping("/{id}")
    public ApiResponse<Void> delete(@PathVariable Long id) {
        paymentVoucherService.delete(id);
        return ApiResponse.<Void>builder()
                .code(200)
                .message("Xóa phiếu chi thành công")
                .build();
    }
}
