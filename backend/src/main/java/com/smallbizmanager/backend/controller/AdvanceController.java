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

import com.smallbizmanager.backend.dto.request.AdvanceRequest;
import com.smallbizmanager.backend.dto.response.AdvanceResponse;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.service.AdvanceService;

import jakarta.validation.Valid;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// Tạm ứng lương trong kỳ (quyết toán trừ vào thực nhận cùng kỳ)
@RestController
@RequestMapping("/api/advances")
@PreAuthorize("hasAnyRole('ADMIN', 'OWNER')")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class AdvanceController {

    AdvanceService advanceService;

    @PostMapping("")
    public ApiResponse<AdvanceResponse> create(@Valid @RequestBody AdvanceRequest request) {
        return ApiResponse.<AdvanceResponse>builder()
                .code(200)
                .message("Lưu tạm ứng thành công")
                .data(advanceService.create(request))
                .build();
    }

    @GetMapping("")
    public ApiResponse<List<AdvanceResponse>> listByPeriod(
            @RequestParam(name = "month", required = false) String month) {
        return ApiResponse.<List<AdvanceResponse>>builder()
                .code(200)
                .message("Lấy tạm ứng thành công")
                .data(advanceService.listByPeriod(month))
                .build();
    }

    @DeleteMapping("/{id}")
    public ApiResponse<Void> delete(@PathVariable Long id) {
        advanceService.delete(id);
        return ApiResponse.<Void>builder()
                .code(200)
                .message("Xóa tạm ứng thành công")
                .build();
    }
}
