package com.smallbizmanager.backend.controller;

import java.util.List;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.WarehouseResponse;
import com.smallbizmanager.backend.service.WarehouseService;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

@RestController
@RequestMapping("/api/warehouses")
@PreAuthorize("hasAnyRole('OWNER', 'WAREHOUSE_STAFF', 'ACCOUNTANT', 'SALES_STAFF')")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
@Validated
public class WarehouseController {

    WarehouseService warehouseService;

    // FE dùng cho hóa đơn bán hàng và phiếu kiểm kê; hiện hệ thống chỉ có một kho mặc định
    @GetMapping("")
    public ApiResponse<List<WarehouseResponse>> getWarehouses() {
        return ApiResponse.<List<WarehouseResponse>>builder()
                .code(200)
                .message("Lấy danh sách kho thành công")
                .data(warehouseService.getWarehouses())
                .build();
    }
}
