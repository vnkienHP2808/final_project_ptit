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

import com.smallbizmanager.backend.dto.request.RevenueRecordRequest;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.RevenueRecordResponse;
import com.smallbizmanager.backend.service.RevenueService;

import jakarta.validation.Valid;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// Nhập doanh số cho NV hưởng lương theo doanh thu (làm căn cứ tính hoa hồng)
@RestController
@RequestMapping("/api/revenue-records")
@PreAuthorize("hasAnyRole('ADMIN', 'OWNER')")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class RevenueController {

    RevenueService revenueService;

    @PostMapping("")
    public ApiResponse<RevenueRecordResponse> upsert(
            @Valid @RequestBody RevenueRecordRequest request) {
        return ApiResponse.<RevenueRecordResponse>builder()
                .code(200)
                .message("Lưu doanh số thành công")
                .data(revenueService.upsert(request))
                .build();
    }

    @GetMapping("")
    public ApiResponse<List<RevenueRecordResponse>> listByMonth(
            @RequestParam Long employeeId,
            @RequestParam(name = "month", required = false) String month) {
        return ApiResponse.<List<RevenueRecordResponse>>builder()
                .code(200)
                .message("Lấy doanh số thành công")
                .data(revenueService.listByMonth(employeeId, month))
                .build();
    }

    @DeleteMapping("/{id}")
    public ApiResponse<Void> delete(@PathVariable Long id) {
        revenueService.delete(id);
        return ApiResponse.<Void>builder()
                .code(200)
                .message("Xóa dòng doanh số thành công")
                .build();
    }
}
