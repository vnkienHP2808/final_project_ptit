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
import com.smallbizmanager.backend.dto.request.CreateTaxPolicyRequest;
import com.smallbizmanager.backend.dto.request.UpdateTaxPolicyRequest;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.TaxPolicyResponse;
import com.smallbizmanager.backend.service.TaxPolicyService;

import jakarta.validation.Valid;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// UC19: cấu hình biểu thuế TNCN lũy tiến theo thời gian.
// Tách khỏi salary_rules vì một biểu thuế gồm nhiều bậc, không phải một giá trị số.
@RestController
@RequestMapping("/api/tax-policies")
@PreAuthorize("hasAnyRole('OWNER', 'ACCOUNTANT')")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
@Validated
public class TaxPolicyController {

    TaxPolicyService taxPolicyService;

    @GetMapping("")
    public ApiResponse<List<TaxPolicyResponse>> list() {
        return ApiResponse.<List<TaxPolicyResponse>>builder()
                .code(200)
                .message("Lấy danh sách biểu thuế TNCN thành công")
                .data(taxPolicyService.list())
                .build();
    }

    // Biểu thuế đang hiệu lực tại ngày truyền vào (mặc định hôm nay).
    @GetMapping("/effective")
    public ApiResponse<TaxPolicyResponse> effective(
            @RequestParam(name = "date", required = false)
            @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate date) {
        return ApiResponse.<TaxPolicyResponse>builder()
                .code(200)
                .message("Lấy biểu thuế TNCN đang hiệu lực thành công")
                .data(taxPolicyService.findEffective(date == null ? LocalDate.now(BusinessClockConfig.ZONE) : date))
                .build();
    }

    @GetMapping("/{id}")
    public ApiResponse<TaxPolicyResponse> get(@PathVariable(name = "id") Long id) {
        return ApiResponse.<TaxPolicyResponse>builder()
                .code(200)
                .message("Lấy biểu thuế TNCN thành công")
                .data(taxPolicyService.get(id))
                .build();
    }

    @PostMapping("")
    @ResponseStatus(HttpStatus.CREATED)
    public ApiResponse<TaxPolicyResponse> create(
            @Valid @RequestBody CreateTaxPolicyRequest request) {
        return ApiResponse.<TaxPolicyResponse>builder()
                .code(201)
                .message("Tạo biểu thuế TNCN thành công")
                .data(taxPolicyService.create(request))
                .build();
    }

    @PutMapping("/{id}")
    public ApiResponse<TaxPolicyResponse> update(
            @PathVariable(name = "id") Long id,
            @Valid @RequestBody UpdateTaxPolicyRequest request) {
        return ApiResponse.<TaxPolicyResponse>builder()
                .code(200)
                .message("Cập nhật biểu thuế TNCN thành công")
                .data(taxPolicyService.update(id, request))
                .build();
    }

    @DeleteMapping("/{id}")
    public ApiResponse<Void> delete(@PathVariable(name = "id") Long id) {
        boolean hardDeleted = taxPolicyService.delete(id);
        return ApiResponse.<Void>builder()
                .code(200)
                .message(hardDeleted
                        ? "Xóa biểu thuế TNCN thành công"
                        : "Biểu thuế đã từng hiệu lực, đã đóng hiệu lực đến hết hôm qua")
                .data(null)
                .build();
    }
}
