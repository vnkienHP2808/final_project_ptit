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

import com.smallbizmanager.backend.dto.request.PayrollCustomItemRequest;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.PayrollCustomItemResponse;
import com.smallbizmanager.backend.service.PayrollCustomItemService;

import jakarta.validation.Valid;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// Khoản lương tùy chỉnh từng người từng kỳ
@RestController
@RequestMapping("/api/payroll-custom-items")
@PreAuthorize("hasAnyRole('ADMIN', 'OWNER')")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class PayrollCustomItemController {

    PayrollCustomItemService payrollCustomItemService;

    @PostMapping("")
    public ApiResponse<PayrollCustomItemResponse> create(
            @Valid @RequestBody PayrollCustomItemRequest request) {
        return ApiResponse.<PayrollCustomItemResponse>builder()
                .code(200)
                .message("Lưu khoản tùy chỉnh thành công")
                .data(payrollCustomItemService.create(request))
                .build();
    }

    @GetMapping("")
    public ApiResponse<List<PayrollCustomItemResponse>> listByPeriod(@RequestParam String month) {
        return ApiResponse.<List<PayrollCustomItemResponse>>builder()
                .code(200)
                .message("Lấy khoản tùy chỉnh thành công")
                .data(payrollCustomItemService.listByPeriod(month))
                .build();
    }

    @DeleteMapping("/{id}")
    public ApiResponse<Void> delete(@PathVariable Long id) {
        payrollCustomItemService.delete(id);
        return ApiResponse.<Void>builder()
                .code(200)
                .message("Xóa khoản tùy chỉnh thành công")
                .build();
    }
}
