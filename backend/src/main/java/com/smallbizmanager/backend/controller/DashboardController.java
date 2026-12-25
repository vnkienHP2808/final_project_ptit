package com.smallbizmanager.backend.controller;

import java.time.LocalDate;
import java.time.YearMonth;
import java.time.format.DateTimeParseException;

import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.http.HttpStatus;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.DebtSummaryResponse;
import com.smallbizmanager.backend.dto.response.InventorySummaryResponse;
import com.smallbizmanager.backend.dto.response.RevenueChartResponse;
import com.smallbizmanager.backend.dto.response.RevenueSummaryResponse;
import com.smallbizmanager.backend.dto.response.StaffCostResponse;
import com.smallbizmanager.backend.enums.DashboardPeriod;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.service.DashboardService;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

@RestController
@RequestMapping("/api/dashboard")
@PreAuthorize("hasAnyRole('ADMIN', 'OWNER')")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
@Validated
public class DashboardController {

    DashboardService dashboardService;

    // period = CUSTOM thì bắt buộc truyền from và to (yyyy-MM-dd); các kỳ khác bỏ qua from, to
    @GetMapping("/revenue")
    public ApiResponse<RevenueSummaryResponse> getRevenue(
            @RequestParam(name = "period", required = false, defaultValue = "THIS_MONTH") DashboardPeriod period,
            @RequestParam(name = "from", required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate from,
            @RequestParam(name = "to", required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate to) {
        return ApiResponse.<RevenueSummaryResponse>builder()
                .code(200)
                .message("Lấy doanh thu thành công")
                .data(dashboardService.getRevenueSummary(period, from, to))
                .build();
    }

    @GetMapping("/inventory")
    public ApiResponse<InventorySummaryResponse> getInventory() {
        return ApiResponse.<InventorySummaryResponse>builder()
                .code(200)
                .message("Lấy tồn kho thành công")
                .data(dashboardService.getInventorySummary())
                .build();
    }

    @GetMapping("/debts")
    public ApiResponse<DebtSummaryResponse> getDebts() {
        return ApiResponse.<DebtSummaryResponse>builder()
                .code(200)
                .message("Lấy công nợ thành công")
                .data(dashboardService.getDebtSummary())
                .build();
    }

    // period (kèm from, to nếu CUSTOM) để biểu đồ đi theo cùng kỳ với thẻ doanh thu
    @GetMapping("/revenue-chart")
    public ApiResponse<RevenueChartResponse> getRevenueChart(
            @RequestParam(name = "period", required = false) DashboardPeriod period,
            @RequestParam(name = "from", required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate from,
            @RequestParam(name = "to", required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate to,
            @RequestParam(name = "days", required = false) @Min(1) @Max(31) Integer days) {
        return ApiResponse.<RevenueChartResponse>builder()
                .code(200)
                .message("Lấy biểu đồ doanh thu thành công")
                .data(dashboardService.getRevenueChart(period, from, to, days))
                .build();
    }

    @GetMapping("/staff-cost")
    public ApiResponse<StaffCostResponse> getStaffCost(
            @RequestParam(name = "month", required = false) String month) {
        YearMonth yearMonth;
        try {
            yearMonth = month == null ? YearMonth.now(DashboardService.ZONE) : YearMonth.parse(month);
        } catch (DateTimeParseException e) {
            throw new AppException(
                    "INVALID_MONTH", "Tháng phải có định dạng yyyy-MM (ví dụ 2026-10)", HttpStatus.BAD_REQUEST);
        }
        return ApiResponse.<StaffCostResponse>builder()
                .code(200)
                .message("Lấy chi phí nhân sự thành công")
                .data(dashboardService.getStaffCost(yearMonth))
                .build();
    }

    @PostMapping("/refresh")
    public ApiResponse<Void> refresh() {
        dashboardService.refreshCache();
        return ApiResponse.<Void>builder()
                .code(200)
                .message("Đã làm mới dữ liệu dashboard")
                .build();
    }
}
