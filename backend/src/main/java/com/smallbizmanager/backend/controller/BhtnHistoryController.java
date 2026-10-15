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

import com.smallbizmanager.backend.dto.request.BhtnHistoryRequest;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.BhtnHistoryResponse;
import com.smallbizmanager.backend.service.BhtnHistoryService;

import jakarta.validation.Valid;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// Lịch sử đóng BHTN ngoài hệ thống (để trừ khi tính trợ cấp thôi/mất việc)
@RestController
@RequestMapping("/api/bhtn-history")
@PreAuthorize("hasAnyRole('ADMIN', 'OWNER')")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class BhtnHistoryController {

    BhtnHistoryService bhtnHistoryService;

    @PostMapping("")
    public ApiResponse<BhtnHistoryResponse> upsert(@Valid @RequestBody BhtnHistoryRequest request) {
        return ApiResponse.<BhtnHistoryResponse>builder()
                .code(200)
                .message("Lưu lịch sử đóng BHTN thành công")
                .data(bhtnHistoryService.upsert(request))
                .build();
    }

    @GetMapping("")
    public ApiResponse<List<BhtnHistoryResponse>> listByEmployee(@RequestParam Long employeeId) {
        return ApiResponse.<List<BhtnHistoryResponse>>builder()
                .code(200)
                .message("Lấy lịch sử đóng BHTN thành công")
                .data(bhtnHistoryService.listByEmployee(employeeId))
                .build();
    }

    @DeleteMapping("/{id}")
    public ApiResponse<Void> delete(@PathVariable Long id) {
        bhtnHistoryService.delete(id);
        return ApiResponse.<Void>builder()
                .code(200)
                .message("Xóa lịch sử đóng BHTN thành công")
                .build();
    }
}
