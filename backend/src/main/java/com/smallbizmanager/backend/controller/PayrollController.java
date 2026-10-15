package com.smallbizmanager.backend.controller;

import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import com.smallbizmanager.backend.dto.request.PayrollUpdateRequest;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.PayrollDetailResponse;
import com.smallbizmanager.backend.dto.response.PayrollTableResponse;
import com.smallbizmanager.backend.dto.response.PayslipResponse;
import com.smallbizmanager.backend.enums.RunType;
import com.smallbizmanager.backend.security.CustomUserDetails;
import com.smallbizmanager.backend.service.PayrollService;

import jakarta.validation.Valid;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

@RestController
@RequestMapping("/api/payrolls")
@PreAuthorize("hasAnyRole('ADMIN', 'OWNER')")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class PayrollController {

    PayrollService payrollService;

    // Tính / tính lại bảng lương tháng, lưu nháp (DRAFT).
    // runType=ADVANCE: bảng tạm ứng giữa tháng (mặc định OFFICIAL)
    @PostMapping("/calculate")
    public ApiResponse<PayrollTableResponse> calculate(
            @RequestParam(name = "month", required = false) String month,
            @RequestParam(name = "runType", required = false) RunType runType) {
        return ApiResponse.<PayrollTableResponse>builder()
                .code(200)
                .message("Tính lương thành công")
                .data(payrollService.calculate(month, runType))
                .build();
    }

    // Xem bảng lương 1 kỳ (mặc định lượt chính thức)
    @GetMapping("")
    public ApiResponse<PayrollTableResponse> getTable(
            @RequestParam(name = "month", required = false) String month,
            @RequestParam(name = "runType", required = false) RunType runType) {
        return ApiResponse.<PayrollTableResponse>builder()
                .code(200)
                .message("Lấy bảng lương thành công")
                .data(payrollService.getTable(month, runType))
                .build();
    }

    // Chi tiết 1 dòng lương kèm lịch sử sửa tay
    @GetMapping("/{id}")
    public ApiResponse<PayrollDetailResponse> getDetail(@PathVariable Long id) {
        return ApiResponse.<PayrollDetailResponse>builder()
                .code(200)
                .message("Lấy chi tiết lương thành công")
                .data(payrollService.getDetail(id))
                .build();
    }

    // Sửa thủ công dòng lương nháp (bắt buộc nhập lý do, có ghi log)
    @PutMapping("/{id}")
    public ApiResponse<PayrollDetailResponse> updateRow(
            @PathVariable Long id,
            @Valid @RequestBody PayrollUpdateRequest request,
            @AuthenticationPrincipal CustomUserDetails me) {
        return ApiResponse.<PayrollDetailResponse>builder()
                .code(200)
                .message("Cập nhật lương thành công")
                .data(payrollService.updateRow(id, request, me.getUserId()))
                .build();
    }

    // Chốt lương cả kỳ
    @PostMapping("/finalize")
    public ApiResponse<PayrollTableResponse> finalizePeriod(
            @RequestParam(name = "month", required = false) String month,
            @RequestParam(name = "runType", required = false) RunType runType) {
        return ApiResponse.<PayrollTableResponse>builder()
                .code(200)
                .message("Chốt lương thành công")
                .data(payrollService.finalizePeriod(month, runType))
                .build();
    }

    // Đánh dấu đã chi trả cả kỳ (APPROVED -> PAID)
    @PostMapping("/mark-paid")
    public ApiResponse<PayrollTableResponse> markPaid(
            @RequestParam(name = "month", required = false) String month,
            @RequestParam(name = "runType", required = false) RunType runType) {
        return ApiResponse.<PayrollTableResponse>builder()
                .code(200)
                .message("Chi trả lương thành công")
                .data(payrollService.markPaid(month, runType))
                .build();
    }

    // Phiếu lương 1 nhân viên 1 kỳ (kèm kỳ hạn trả + lãi chậm trả)
    @GetMapping("/{id}/payslip")
    public ApiResponse<PayslipResponse> payslip(@PathVariable Long id) {
        return ApiResponse.<PayslipResponse>builder()
                .code(200)
                .message("Lấy phiếu lương thành công")
                .data(payrollService.payslip(id))
                .build();
    }

    // Xuất bảng lương Excel
    @GetMapping("/export")
    public ResponseEntity<byte[]> export(
            @RequestParam(name = "month", required = false) String month) {
        byte[] file = payrollService.exportExcel(month);
        return ResponseEntity.ok()
                .header(HttpHeaders.CONTENT_DISPOSITION, ContentDisposition.attachment()
                        .filename("bangluong-" + month + ".xlsx")
                        .build().toString())
                .contentType(MediaType.parseMediaType(
                        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"))
                .body(file);
    }

    // Xuất bút toán hạch toán chi phí lương (622/641/642 – 334/338/3335/141/111-112)
    @GetMapping("/export-accounting")
    public ResponseEntity<byte[]> exportAccounting(
            @RequestParam(name = "month", required = false) String month) {
        byte[] file = payrollService.exportAccounting(month);
        return ResponseEntity.ok()
                .header(HttpHeaders.CONTENT_DISPOSITION, ContentDisposition.attachment()
                        .filename("hachtoan-luong-" + month + ".xlsx")
                        .build().toString())
                .contentType(MediaType.parseMediaType(
                        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"))
                .body(file);
    }

    // Xuất tờ khai thuế TNCN kỳ
    @GetMapping("/export-tax")
    public ResponseEntity<byte[]> exportTax(
            @RequestParam(name = "month", required = false) String month) {
        byte[] file = payrollService.exportTax(month);
        return ResponseEntity.ok()
                .header(HttpHeaders.CONTENT_DISPOSITION, ContentDisposition.attachment()
                        .filename("tokhai-tncn-" + month + ".xlsx")
                        .build().toString())
                .contentType(MediaType.parseMediaType(
                        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"))
                .body(file);
    }
}
