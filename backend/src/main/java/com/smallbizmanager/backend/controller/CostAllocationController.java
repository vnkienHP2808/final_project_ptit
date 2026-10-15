package com.smallbizmanager.backend.controller;

import java.util.List;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.smallbizmanager.backend.dto.request.CostAllocationRequest;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.CostAllocationResponse;
import com.smallbizmanager.backend.service.CostAllocationService;

import jakarta.validation.Valid;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// Tỉ lệ phân bổ chi phí lương theo phòng ban
@RestController
@RequestMapping("/api/cost-allocations")
@PreAuthorize("hasAnyRole('ADMIN', 'OWNER')")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class CostAllocationController {

    CostAllocationService costAllocationService;

    @PostMapping("")
    public ApiResponse<CostAllocationResponse> create(
            @Valid @RequestBody CostAllocationRequest request) {
        return ApiResponse.<CostAllocationResponse>builder()
                .code(200)
                .message("Lưu phân bổ thành công")
                .data(costAllocationService.create(request))
                .build();
    }

    @PutMapping("/{id}")
    public ApiResponse<CostAllocationResponse> update(
            @PathVariable Long id, @Valid @RequestBody CostAllocationRequest request) {
        return ApiResponse.<CostAllocationResponse>builder()
                .code(200)
                .message("Cập nhật phân bổ thành công")
                .data(costAllocationService.update(id, request))
                .build();
    }

    @GetMapping("")
    public ApiResponse<List<CostAllocationResponse>> listAll() {
        return ApiResponse.<List<CostAllocationResponse>>builder()
                .code(200)
                .message("Lấy phân bổ thành công")
                .data(costAllocationService.listAll())
                .build();
    }

    @DeleteMapping("/{id}")
    public ApiResponse<Void> delete(@PathVariable Long id) {
        costAllocationService.delete(id);
        return ApiResponse.<Void>builder()
                .code(200)
                .message("Xóa phân bổ thành công")
                .build();
    }
}
