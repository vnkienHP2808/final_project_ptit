package com.smallbizmanager.backend.controller;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.VariantPosResponse;
import com.smallbizmanager.backend.service.ProductVariantService;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

@RestController 
@RequestMapping("/api/variants")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor 
@Validated
public class ProductVariantController {
    
    ProductVariantService productVariantService;

    // chỉ search theo barcode - dùng cho màn hình bán hàng POS
    @GetMapping("/pos")
    @PreAuthorize("hasAnyRole('OWNER', 'SALES_STAFF')")
    public ApiResponse<VariantPosResponse> getVariantPos(
        @RequestParam(name = "keysearch", required = true) String keysearch,
        @RequestParam(name = "warehouseId", required = true) Long warehouseId
    ){

        return ApiResponse.<VariantPosResponse>builder()
                        .code(200)
                        .message("Lấy thông tin sản phẩm thành công")
                        .data(productVariantService.getVariantPos(keysearch, warehouseId))
                        .build();
    }
}
