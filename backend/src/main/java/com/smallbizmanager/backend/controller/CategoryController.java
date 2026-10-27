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

import com.smallbizmanager.backend.dto.request.CategoryRequest;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.CategoryResponse;
import com.smallbizmanager.backend.service.CategoryService;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

@RestController
@RequestMapping("/api/categories")
@PreAuthorize("hasAnyRole('OWNER', 'WAREHOUSE_STAFF', 'ACCOUNTANT')")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
@Validated
public class CategoryController {

    CategoryService categoryService;

    // bảng quản lý nhóm hàng (page, size, search) và bộ lọc/ô chọn nhóm (page=0, size=50)
    @GetMapping("")
    public ApiResponse<Page<CategoryResponse>> getCategories(
        @RequestParam(name = "page", required = false, defaultValue = "0") @Min(0) int page,
        @RequestParam(name = "size", required = false, defaultValue = "10") @Min(1) @Max(50) int size,
        @RequestParam(name = "search", required = false) String search
    ) {
        Pageable pageable = PageRequest.of(page, size, Sort.by(Sort.Direction.ASC, "name"));

        return ApiResponse.<Page<CategoryResponse>>builder()
                .code(200)
                .message("Lấy danh sách nhóm hàng thành công")
                .data(categoryService.getCategories(search, pageable))
                .build();
    }

    @PostMapping("")
    @ResponseStatus(HttpStatus.CREATED)
    public ApiResponse<CategoryResponse> createCategory(@RequestBody @Valid CategoryRequest request) {
        return ApiResponse.<CategoryResponse>builder()
                .code(201)
                .message("Tạo nhóm hàng thành công")
                .data(categoryService.createCategory(request))
                .build();
    }

    @PutMapping("/{id}")
    public ApiResponse<CategoryResponse> updateCategory(
        @PathVariable(name = "id") Long id,
        @RequestBody @Valid CategoryRequest request
    ) {
        return ApiResponse.<CategoryResponse>builder()
                .code(200)
                .message("Cập nhật nhóm hàng thành công")
                .data(categoryService.updateCategory(id, request))
                .build();
    }

    @DeleteMapping("/{id}")
    public ApiResponse<Void> deleteCategory(@PathVariable(name = "id") Long id) {
        categoryService.deleteCategory(id);

        return ApiResponse.<Void>builder()
                .code(200)
                .message("Xóa nhóm hàng thành công")
                .build();
    }
}