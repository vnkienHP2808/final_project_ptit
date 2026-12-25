package com.smallbizmanager.backend.controller;

import java.time.LocalDate;
import java.util.List;

import org.springframework.format.annotation.DateTimeFormat;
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

import com.smallbizmanager.backend.config.BusinessClockConfig;
import com.smallbizmanager.backend.dto.request.CreateSalaryRuleRequest;
import com.smallbizmanager.backend.dto.request.UpdateSalaryRuleRequest;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.SalaryRuleResponse;
import com.smallbizmanager.backend.enums.SalaryRuleKey;
import com.smallbizmanager.backend.enums.SalaryRuleType;
import com.smallbizmanager.backend.service.SalaryRuleService;

import jakarta.validation.Valid;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// UC19: cấu hình quy tắc lương có hiệu lực theo ngày.
// Giá trị ở đây được ưu tiên hơn mặc định payroll.* trong application.yaml.
@RestController
@RequestMapping("/api/salary-rules")
@PreAuthorize("hasAnyRole('OWNER', 'ACCOUNTANT')")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
@Validated
public class SalaryRuleController {

    SalaryRuleService salaryRuleService;

    @GetMapping("")
    public ApiResponse<List<SalaryRuleResponse>> list(
            @RequestParam(name = "type", required = false) SalaryRuleType type,
            @RequestParam(name = "key", required = false) SalaryRuleKey key) {
        return ApiResponse.<List<SalaryRuleResponse>>builder()
                .code(200)
                .message("Lấy danh sách quy tắc lương thành công")
                .data(salaryRuleService.list(type, key))
                .build();
    }

    // Quy tắc đang có hiệu lực tại ngày truyền vào (mặc định hôm nay).
    @GetMapping("/effective")
    public ApiResponse<List<SalaryRuleResponse>> effective(
            @RequestParam(name = "date", required = false)
            @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate date) {
        return ApiResponse.<List<SalaryRuleResponse>>builder()
                .code(200)
                .message("Lấy quy tắc lương đang hiệu lực thành công")
                .data(salaryRuleService.listEffective(date == null ? LocalDate.now(BusinessClockConfig.ZONE) : date))
                .build();
    }

    @GetMapping("/{id}")
    public ApiResponse<SalaryRuleResponse> get(@PathVariable(name = "id") Long id) {
        return ApiResponse.<SalaryRuleResponse>builder()
                .code(200)
                .message("Lấy quy tắc lương thành công")
                .data(salaryRuleService.get(id))
                .build();
    }

    @PostMapping("")
    @ResponseStatus(HttpStatus.CREATED)
    public ApiResponse<SalaryRuleResponse> create(
            @Valid @RequestBody CreateSalaryRuleRequest request) {
        return ApiResponse.<SalaryRuleResponse>builder()
                .code(201)
                .message("Tạo quy tắc lương thành công")
                .data(salaryRuleService.create(request))
                .build();
    }

    @PutMapping("/{id}")
    public ApiResponse<SalaryRuleResponse> update(
            @PathVariable(name = "id") Long id,
            @Valid @RequestBody UpdateSalaryRuleRequest request) {
        return ApiResponse.<SalaryRuleResponse>builder()
                .code(200)
                .message("Cập nhật quy tắc lương thành công")
                .data(salaryRuleService.update(id, request))
                .build();
    }

    @DeleteMapping("/{id}")
    public ApiResponse<Void> delete(@PathVariable(name = "id") Long id) {
        boolean hardDeleted = salaryRuleService.delete(id);
        return ApiResponse.<Void>builder()
                .code(200)
                .message(hardDeleted
                        ? "Xóa quy tắc lương thành công"
                        : "Quy tắc đã từng hiệu lực, đã đóng hiệu lực đến hết hôm qua")
                .data(null)
                .build();
    }
}
