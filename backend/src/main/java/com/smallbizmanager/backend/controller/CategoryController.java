package com.smallbizmanager.backend.controller;

import java.util.List;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.CategoryResponse;
import com.smallbizmanager.backend.service.CategoryService;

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

    // FE dùng cho bộ lọc và ô chọn nhóm sản phẩm; danh mục được seed sẵn
    @GetMapping("")
    public ApiResponse<List<CategoryResponse>> getCategories() {
        return ApiResponse.<List<CategoryResponse>>builder()
                .code(200)
                .message("Lấy danh sách nhóm sản phẩm thành công")
                .data(categoryService.getCategories())
                .build();
    }
}
