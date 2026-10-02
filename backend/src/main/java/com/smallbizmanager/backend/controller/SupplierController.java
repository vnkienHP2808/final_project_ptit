package com.smallbizmanager.backend.controller;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.SupplierResponse;
import com.smallbizmanager.backend.enums.SupplierStatus;
import com.smallbizmanager.backend.service.SupplierService;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

@RestController 
@RequiredArgsConstructor  
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequestMapping("/api/suppliers")
@Validated 
public class SupplierController {

    SupplierService supplierService;

    @GetMapping("/")
    @PreAuthorize ("hasAnyRole('ADMIN', 'OWNER')")
    public ApiResponse<Page<SupplierResponse>> getSuppliers(
        @RequestParam(name = "page", required = false, defaultValue = "0") int page,
        @RequestParam(name = "size", required = false, defaultValue = "10") @Min(10) @Max(50) int size,
        @RequestParam(name = "search", required = false) String search,
        @RequestParam(name = "status", required = false) SupplierStatus status
    ){
        Pageable pageable = PageRequest.of(page, size, Sort.by(Sort.Direction.ASC, "code"));

        Page<SupplierResponse> data = supplierService.getSuppliers(search, status, pageable);

        return ApiResponse.<Page<SupplierResponse>>builder()
                        .code(200)
                        .message("Danh sách nhà cung cấp lấy thành công")
                        .data(data)
                        .build();
    }

    
}
