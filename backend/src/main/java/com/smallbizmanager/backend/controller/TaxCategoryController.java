package com.smallbizmanager.backend.controller;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.http.HttpStatus;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

import com.smallbizmanager.backend.dto.request.CreateTaxCategoryRequest;
import com.smallbizmanager.backend.dto.request.SetTaxForProducts;
import com.smallbizmanager.backend.dto.request.UpdateTaxCategoryRequest;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.TaxCategoryResponse;
import com.smallbizmanager.backend.service.TaxCategoryService;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

@RestController 
@RequestMapping("/api/tax-categories")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor 
@Validated
public class TaxCategoryController {

    TaxCategoryService taxCategoryService;

    // Nhân viên kho cần đọc danh mục thuế khi tạo/cập nhật sản phẩm.
    @GetMapping("")
    @PreAuthorize("hasAnyRole('OWNER', 'ACCOUNTANT', 'WAREHOUSE_STAFF')")
    public ApiResponse<Page<TaxCategoryResponse>> getTaxCategories(
        @RequestParam(name = "page", required = false, defaultValue = "0") @Min(0) int page,
        @RequestParam(name = "size", required = false, defaultValue = "10") @Min(1) @Max(50) int size
    ){

        Pageable pageable = PageRequest.of(page, size, Sort.by(Sort.Direction.ASC, "rate"));

        return ApiResponse.<Page<TaxCategoryResponse>>builder()
                        .code(200)
                        .message("Lấy danh sách thuế thành công")
                        .data(taxCategoryService.getTaxCategories(pageable))
                        .build();
    }

    @PostMapping("")
    @PreAuthorize("hasAnyRole('OWNER', 'ACCOUNTANT')")
    @ResponseStatus(HttpStatus.CREATED)
    public ApiResponse<TaxCategoryResponse> createTaxCategory(@Valid @RequestBody CreateTaxCategoryRequest request){

        return ApiResponse.<TaxCategoryResponse>builder()
                        .code(201)
                        .message("Tạo mới loại thuế thành công")
                        .data(taxCategoryService.createTaxCategory(request))
                        .build();
    }

    @PutMapping("/{id}")
    @PreAuthorize("hasAnyRole('OWNER', 'ACCOUNTANT')")
    public ApiResponse<TaxCategoryResponse> updateTaxCategory(
        @PathVariable(name = "id") Long id,
        @Valid @RequestBody UpdateTaxCategoryRequest request
    ){
        return ApiResponse.<TaxCategoryResponse>builder()
                        .code(200)
                        .message("Cập nhật mức thuế thành công")
                        .data(taxCategoryService.updateTaxCategory(id, request))
                        .build();
    }

    @PutMapping("/{id}/products")
    @PreAuthorize("hasAnyRole('OWNER', 'ACCOUNTANT')")
    public ApiResponse<Void> setTaxForproducts(
        @PathVariable(name = "id") Long id,
        @Valid @RequestBody SetTaxForProducts request
    ){

        taxCategoryService.setTaxForProducts(id, request.productIds());

        return ApiResponse.<Void>builder()
                        .code(200)
                        .message("Gán thuế thành công cho các sản phẩm")
                        .data(null)
                        .build();
    }

    @DeleteMapping("/{id}")
    @PreAuthorize("hasAnyRole('OWNER', 'ACCOUNTANT')")
    public ApiResponse<Void> deleteTaxCategory(@PathVariable(name = "id") Long id) {

        boolean hardDeleted = taxCategoryService.deleteTaxCategory(id);
        return ApiResponse.<Void>builder()
                        .code(200)
                        .message(hardDeleted
                                ? "Xóa mức thuế thành công"
                                : "Mức thuế đang được sử dụng, đã chuyển sang ngừng hiệu lực từ hôm nay")
                        .data(null)
                        .build();
    }
}
