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

import com.smallbizmanager.backend.dto.request.ProductionRecordRequest;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.ProductionRecordResponse;
import com.smallbizmanager.backend.service.ProductionService;

import jakarta.validation.Valid;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// Nhập sản lượng cho NV hưởng lương sản phẩm/khoán (làm căn cứ tính lương PIECE)
@RestController
@RequestMapping("/api/production-records")
@PreAuthorize("hasAnyRole('ADMIN', 'OWNER')")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class ProductionController {

    ProductionService productionService;

    @PostMapping("")
    public ApiResponse<ProductionRecordResponse> upsert(
            @Valid @RequestBody ProductionRecordRequest request) {
        return ApiResponse.<ProductionRecordResponse>builder()
                .code(200)
                .message("Lưu sản lượng thành công")
                .data(productionService.upsert(request))
                .build();
    }

    @GetMapping("")
    public ApiResponse<List<ProductionRecordResponse>> listByMonth(
            @RequestParam Long employeeId,
            @RequestParam(name = "month", required = false) String month) {
        return ApiResponse.<List<ProductionRecordResponse>>builder()
                .code(200)
                .message("Lấy sản lượng thành công")
                .data(productionService.listByMonth(employeeId, month))
                .build();
    }

    @DeleteMapping("/{id}")
    public ApiResponse<Void> delete(@PathVariable Long id) {
        productionService.delete(id);
        return ApiResponse.<Void>builder()
                .code(200)
                .message("Xóa dòng sản lượng thành công")
                .build();
    }
}
