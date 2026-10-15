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

import com.smallbizmanager.backend.dto.request.KpiRecordRequest;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.KpiRecordResponse;
import com.smallbizmanager.backend.service.KpiRecordService;

import jakarta.validation.Valid;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// Điểm KPI tháng → thưởng KPI cộng vào thu nhập cùng kỳ
@RestController
@RequestMapping("/api/kpi-records")
@PreAuthorize("hasAnyRole('ADMIN', 'OWNER')")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class KpiRecordController {

    KpiRecordService kpiRecordService;

    @PostMapping("")
    public ApiResponse<KpiRecordResponse> upsert(@Valid @RequestBody KpiRecordRequest request) {
        return ApiResponse.<KpiRecordResponse>builder()
                .code(200)
                .message("Lưu điểm KPI thành công")
                .data(kpiRecordService.upsert(request))
                .build();
    }

    @GetMapping("")
    public ApiResponse<List<KpiRecordResponse>> listByPeriod(@RequestParam String month) {
        return ApiResponse.<List<KpiRecordResponse>>builder()
                .code(200)
                .message("Lấy điểm KPI thành công")
                .data(kpiRecordService.listByPeriod(month))
                .build();
    }

    @DeleteMapping("/{id}")
    public ApiResponse<Void> delete(@PathVariable Long id) {
        kpiRecordService.delete(id);
        return ApiResponse.<Void>builder()
                .code(200)
                .message("Xóa điểm KPI thành công")
                .build();
    }
}
