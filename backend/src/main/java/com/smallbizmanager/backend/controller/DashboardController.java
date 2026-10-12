package com.smallbizmanager.backend.controller;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.DebtSummaryResponse;
import com.smallbizmanager.backend.dto.response.InventorySummaryResponse;
import com.smallbizmanager.backend.dto.response.RevenueChartResponse;
import com.smallbizmanager.backend.dto.response.RevenueSummaryResponse;
import com.smallbizmanager.backend.enums.DashboardPeriod;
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

    @GetMapping("/revenue")
    public ApiResponse<RevenueSummaryResponse> getRevenue(
            @RequestParam(name = "period", required = false, defaultValue = "THIS_MONTH") DashboardPeriod period) {
        return ApiResponse.<RevenueSummaryResponse>builder()
                .code(200)
                .message("Lấy doanh thu thành công")
                .data(dashboardService.getRevenueSummary(period))
                .build();
    }

    // Tồn kho: tổng giá trị + top sản phẩm sắp hết
    @GetMapping("/inventory")
    public ApiResponse<InventorySummaryResponse> getInventory() {
        return ApiResponse.<InventorySummaryResponse>builder()
                .code(200)
                .message("Lấy tồn kho thành công")
                .data(dashboardService.getInventorySummary())
                .build();
    }

    // Công nợ: tổng phải thu + tổng phải trả
    @GetMapping("/debts")
    public ApiResponse<DebtSummaryResponse> getDebts() {
        return ApiResponse.<DebtSummaryResponse>builder()
                .code(200)
                .message("Lấy công nợ thành công")
                .data(dashboardService.getDebtSummary())
                .build();
    }

    // Biểu đồ doanh thu N ngày gần nhất (mặc định 7)
    @GetMapping("/revenue-chart")
    public ApiResponse<RevenueChartResponse> getRevenueChart(
            @RequestParam(name = "days", required = false, defaultValue = "7") @Min(1) @Max(31) int days) {
        return ApiResponse.<RevenueChartResponse>builder()
                .code(200)
                .message("Lấy biểu đồ doanh thu thành công")
                .data(dashboardService.getRevenueChart(days))
                .build();
    }
}
