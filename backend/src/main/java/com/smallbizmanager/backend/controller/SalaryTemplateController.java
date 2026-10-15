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
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import com.smallbizmanager.backend.dto.request.SalaryTemplateRequest;
import com.smallbizmanager.backend.dto.request.TemplateItemRequest;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.PayrollCustomItemResponse;
import com.smallbizmanager.backend.dto.response.SalaryTemplateResponse;
import com.smallbizmanager.backend.dto.response.TemplateItemResponse;
import com.smallbizmanager.backend.service.SalaryTemplateService;

import jakarta.validation.Valid;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// Mẫu bảng lương: bộ khoản tùy chỉnh dùng chung + áp vào kỳ
@RestController
@RequestMapping("/api/salary-templates")
@PreAuthorize("hasAnyRole('ADMIN', 'OWNER')")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class SalaryTemplateController {

    SalaryTemplateService salaryTemplateService;

    @PostMapping("")
    public ApiResponse<SalaryTemplateResponse> createTemplate(
            @Valid @RequestBody SalaryTemplateRequest request) {
        return ApiResponse.<SalaryTemplateResponse>builder()
                .code(200)
                .message("Lưu mẫu bảng lương thành công")
                .data(salaryTemplateService.createTemplate(request))
                .build();
    }

    @PutMapping("/{id}")
    public ApiResponse<SalaryTemplateResponse> updateTemplate(
            @PathVariable Long id, @Valid @RequestBody SalaryTemplateRequest request) {
        return ApiResponse.<SalaryTemplateResponse>builder()
                .code(200)
                .message("Cập nhật mẫu thành công")
                .data(salaryTemplateService.updateTemplate(id, request))
                .build();
    }

    @GetMapping("")
    public ApiResponse<List<SalaryTemplateResponse>> listTemplates() {
        return ApiResponse.<List<SalaryTemplateResponse>>builder()
                .code(200)
                .message("Lấy mẫu bảng lương thành công")
                .data(salaryTemplateService.listTemplates())
                .build();
    }

    @DeleteMapping("/{id}")
    public ApiResponse<Void> deleteTemplate(@PathVariable Long id) {
        salaryTemplateService.deleteTemplate(id);
        return ApiResponse.<Void>builder()
                .code(200)
                .message("Xóa mẫu thành công")
                .build();
    }

    @PostMapping("/items")
    public ApiResponse<TemplateItemResponse> createItem(
            @Valid @RequestBody TemplateItemRequest request) {
        return ApiResponse.<TemplateItemResponse>builder()
                .code(200)
                .message("Lưu khoản trong mẫu thành công")
                .data(salaryTemplateService.createItem(request))
                .build();
    }

    @GetMapping("/{id}/items")
    public ApiResponse<List<TemplateItemResponse>> listItems(@PathVariable Long id) {
        return ApiResponse.<List<TemplateItemResponse>>builder()
                .code(200)
                .message("Lấy khoản trong mẫu thành công")
                .data(salaryTemplateService.listItems(id))
                .build();
    }

    @DeleteMapping("/items/{id}")
    public ApiResponse<Void> deleteItem(@PathVariable Long id) {
        salaryTemplateService.deleteItem(id);
        return ApiResponse.<Void>builder()
                .code(200)
                .message("Xóa khoản trong mẫu thành công")
                .build();
    }

    @PostMapping("/{id}/apply")
    public ApiResponse<List<PayrollCustomItemResponse>> applyTemplate(
            @PathVariable Long id, @RequestParam String month) {
        return ApiResponse.<List<PayrollCustomItemResponse>>builder()
                .code(200)
                .message("Áp mẫu vào kỳ thành công")
                .data(salaryTemplateService.applyTemplate(id, month))
                .build();
    }
}
