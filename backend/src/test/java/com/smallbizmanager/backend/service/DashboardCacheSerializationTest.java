package com.smallbizmanager.backend.service;

import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.YearMonth;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.data.redis.serializer.RedisSerializer;

import com.smallbizmanager.backend.dto.response.DebtSummaryResponse;
import com.smallbizmanager.backend.dto.response.InventorySummaryResponse;
import com.smallbizmanager.backend.dto.response.RevenueChartResponse;
import com.smallbizmanager.backend.dto.response.RevenueSummaryResponse;
import com.smallbizmanager.backend.dto.response.StaffCostResponse;
import com.smallbizmanager.backend.dto.response.SupplierDebtSummaryResponse;
import com.smallbizmanager.backend.enums.ChartGranularity;
import com.smallbizmanager.backend.enums.DashboardPeriod;

// Không cần Redis server: chỉ kiểm tra Jackson serialize được các DTO mà
// DashboardService đánh dấu @Cacheable (tránh lỗi runtime khi ghi cache)
class DashboardCacheSerializationTest {

    RedisSerializer<Object> serializer = RedisSerializer.json();

    @Test
    void allCachedDtos_SerializeWithRedisJson() {
        List<Object> dtos = List.of(
                new RevenueSummaryResponse(DashboardPeriod.THIS_MONTH,
                        LocalDate.of(2026, 10, 1), LocalDate.of(2026, 10, 12),
                        new BigDecimal("1000"), new BigDecimal("400"),
                        new BigDecimal("100"), new BigDecimal("500"), 5L,
                        new RevenueSummaryResponse.PreviousPeriodResponse(
                                LocalDate.of(2026, 9, 1), LocalDate.of(2026, 9, 12),
                                new BigDecimal("900"), new BigDecimal("450"), 4L),
                        false, "DEDUCTION"),
                new InventorySummaryResponse(new BigDecimal("2000"), 1,
                        List.of(new InventorySummaryResponse.LowStockItemResponse(
                                1L, "SKU-1", "Biến thể 1", "Sản phẩm 1",
                                new BigDecimal("2"), new BigDecimal("5")))),
                new DebtSummaryResponse(new BigDecimal("400"), 3, new BigDecimal("50"), 1,
                        List.of(new SupplierDebtSummaryResponse(
                                1L, "NCC-01", "Nhà cung cấp A",
                                new BigDecimal("400"), new BigDecimal("50"),
                                new BigDecimal("100"), new BigDecimal("300")))),
                new RevenueChartResponse(2, ChartGranularity.DAY,
                        LocalDate.of(2026, 10, 11), LocalDate.of(2026, 10, 12),
                        new BigDecimal("100"), new BigDecimal("60"), 1L,
                        List.of(
                                new RevenueChartResponse.DailyPointResponse(
                                        LocalDate.of(2026, 10, 11), BigDecimal.ZERO, BigDecimal.ZERO, 0L),
                                new RevenueChartResponse.DailyPointResponse(
                                        LocalDate.of(2026, 10, 12), new BigDecimal("100"),
                                        new BigDecimal("60"), 1L)),
                        false, "DEDUCTION"),
                new StaffCostResponse(YearMonth.of(2026, 10), 10L, new BigDecimal("50000000"), false));

        for (Object dto : dtos) {
            byte[] bytes = serializer.serialize(dto);
            assertThat(bytes).isNotEmpty();
            Object roundTrip = serializer.deserialize(bytes);
            assertThat(roundTrip).isInstanceOf(dto.getClass());
        }
    }
}
