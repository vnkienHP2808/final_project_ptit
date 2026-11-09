package com.smallbizmanager.backend.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.time.LocalDate;

import org.junit.jupiter.api.Test;

import com.smallbizmanager.backend.enums.DashboardPeriod;
import com.smallbizmanager.backend.exception.AppException;

class DashboardPeriodResolverTest {

    private static final LocalDate TODAY = LocalDate.of(2026, 10, 12); // thứ 2

    @Test
    void resolveRange_CoversCurrentPeriods() {
        assertThat(resolve(DashboardPeriod.TODAY))
                .isEqualTo(new DashboardPeriodResolver.DateRange(TODAY, TODAY));
        assertThat(resolve(DashboardPeriod.THIS_WEEK))
                .isEqualTo(new DashboardPeriodResolver.DateRange(TODAY, TODAY));
        assertThat(resolve(DashboardPeriod.THIS_MONTH))
                .isEqualTo(new DashboardPeriodResolver.DateRange(LocalDate.of(2026, 10, 1), TODAY));
        assertThat(resolve(DashboardPeriod.THIS_QUARTER))
                .isEqualTo(new DashboardPeriodResolver.DateRange(LocalDate.of(2026, 10, 1), TODAY));
        assertThat(resolve(DashboardPeriod.THIS_YEAR))
                .isEqualTo(new DashboardPeriodResolver.DateRange(LocalDate.of(2026, 1, 1), TODAY));
    }

    @Test
    void resolveRange_CoversPastPeriods() {
        assertThat(resolve(DashboardPeriod.YESTERDAY))
                .isEqualTo(new DashboardPeriodResolver.DateRange(
                        LocalDate.of(2026, 10, 11), LocalDate.of(2026, 10, 11)));
        assertThat(resolve(DashboardPeriod.LAST_WEEK))
                .isEqualTo(new DashboardPeriodResolver.DateRange(
                        LocalDate.of(2026, 10, 5), LocalDate.of(2026, 10, 11)));
        assertThat(resolve(DashboardPeriod.LAST_MONTH))
                .isEqualTo(new DashboardPeriodResolver.DateRange(
                        LocalDate.of(2026, 9, 1), LocalDate.of(2026, 9, 30)));
        assertThat(resolve(DashboardPeriod.LAST_QUARTER))
                .isEqualTo(new DashboardPeriodResolver.DateRange(
                        LocalDate.of(2026, 7, 1), LocalDate.of(2026, 9, 30)));
        assertThat(resolve(DashboardPeriod.LAST_YEAR))
                .isEqualTo(new DashboardPeriodResolver.DateRange(
                        LocalDate.of(2025, 1, 1), LocalDate.of(2025, 12, 31)));
    }

    @Test
    void resolveRange_HandlesYearBoundary() {
        assertThat(DashboardPeriodResolver.resolveRange(
                DashboardPeriod.LAST_MONTH, LocalDate.of(2027, 1, 15), null, null))
                .isEqualTo(new DashboardPeriodResolver.DateRange(
                        LocalDate.of(2026, 12, 1), LocalDate.of(2026, 12, 31)));
        assertThat(DashboardPeriodResolver.resolveRange(
                DashboardPeriod.LAST_QUARTER, LocalDate.of(2027, 2, 10), null, null))
                .isEqualTo(new DashboardPeriodResolver.DateRange(
                        LocalDate.of(2026, 10, 1), LocalDate.of(2026, 12, 31)));
    }

    @Test
    void resolveRange_UsesCustomFromAndTo() {
        assertThat(DashboardPeriodResolver.resolveRange(
                DashboardPeriod.CUSTOM, TODAY, LocalDate.of(2026, 9, 1), LocalDate.of(2026, 9, 30)))
                .isEqualTo(new DashboardPeriodResolver.DateRange(
                        LocalDate.of(2026, 9, 1), LocalDate.of(2026, 9, 30)));
    }

    @Test
    void resolveRange_ClampsCustomEndToToday() {
        assertThat(DashboardPeriodResolver.resolveRange(
                DashboardPeriod.CUSTOM, TODAY, LocalDate.of(2026, 10, 1), LocalDate.of(2026, 10, 20)))
                .isEqualTo(new DashboardPeriodResolver.DateRange(
                        LocalDate.of(2026, 10, 1), TODAY));
    }

    @Test
    void resolveRange_RejectsInvalidCustomRange() {
        assertThatThrownBy(() -> DashboardPeriodResolver.resolveRange(
                DashboardPeriod.CUSTOM, TODAY, null, TODAY))
                .isInstanceOf(AppException.class)
                .hasMessageContaining("Vui lòng chọn");

        assertThatThrownBy(() -> DashboardPeriodResolver.resolveRange(
                DashboardPeriod.CUSTOM, TODAY, LocalDate.of(2026, 10, 10), LocalDate.of(2026, 10, 1)))
                .isInstanceOf(AppException.class)
                .hasMessageContaining("sau ngày kết thúc");

        assertThatThrownBy(() -> DashboardPeriodResolver.resolveRange(
                DashboardPeriod.CUSTOM, TODAY, LocalDate.of(2026, 10, 13), LocalDate.of(2026, 10, 13)))
                .isInstanceOf(AppException.class)
                .hasMessageContaining("tương lai");

        assertThatThrownBy(() -> DashboardPeriodResolver.resolveRange(
                DashboardPeriod.CUSTOM, TODAY, TODAY.minusDays(366), TODAY))
                .isInstanceOf(AppException.class)
                .hasMessageContaining("tối đa 366 ngày");
    }

    @Test
    void resolveRange_AllowsExactly366Days() {
        DashboardPeriodResolver.DateRange range = DashboardPeriodResolver.resolveRange(
                DashboardPeriod.CUSTOM, TODAY, TODAY.minusDays(365), TODAY);

        assertThat(range.days()).isEqualTo(366);
    }

    @Test
    void previousRange_ShiftsByPeriodType() {
        assertThat(DashboardPeriodResolver.previousRange(
                DashboardPeriod.TODAY, range(LocalDate.of(2026, 10, 12), LocalDate.of(2026, 10, 12))))
                .isEqualTo(range(LocalDate.of(2026, 10, 11), LocalDate.of(2026, 10, 11)));
        assertThat(DashboardPeriodResolver.previousRange(
                DashboardPeriod.LAST_WEEK, range(LocalDate.of(2026, 10, 5), LocalDate.of(2026, 10, 11))))
                .isEqualTo(range(LocalDate.of(2026, 9, 28), LocalDate.of(2026, 10, 4)));
        assertThat(DashboardPeriodResolver.previousRange(
                DashboardPeriod.THIS_MONTH, range(LocalDate.of(2026, 10, 1), LocalDate.of(2026, 10, 12))))
                .isEqualTo(range(LocalDate.of(2026, 9, 1), LocalDate.of(2026, 9, 12)));
        assertThat(DashboardPeriodResolver.previousRange(
                DashboardPeriod.LAST_MONTH, range(LocalDate.of(2026, 9, 1), LocalDate.of(2026, 9, 30))))
                .isEqualTo(range(LocalDate.of(2026, 8, 1), LocalDate.of(2026, 8, 31)));
        assertThat(DashboardPeriodResolver.previousRange(
                DashboardPeriod.LAST_QUARTER, range(LocalDate.of(2026, 7, 1), LocalDate.of(2026, 9, 30))))
                .isEqualTo(range(LocalDate.of(2026, 4, 1), LocalDate.of(2026, 6, 30)));
        assertThat(DashboardPeriodResolver.previousRange(
                DashboardPeriod.LAST_YEAR, range(LocalDate.of(2025, 1, 1), LocalDate.of(2025, 12, 31))))
                .isEqualTo(range(LocalDate.of(2024, 1, 1), LocalDate.of(2024, 12, 31)));
    }

    @Test
    void previousRange_ForCustomUsesSameNumberOfDays() {
        assertThat(DashboardPeriodResolver.previousRange(
                DashboardPeriod.CUSTOM, range(LocalDate.of(2026, 10, 1), LocalDate.of(2026, 10, 10))))
                .isEqualTo(range(LocalDate.of(2026, 9, 21), LocalDate.of(2026, 9, 30)));
    }

    private static DashboardPeriodResolver.DateRange resolve(DashboardPeriod period) {
        return DashboardPeriodResolver.resolveRange(period, TODAY, null, null);
    }

    private static DashboardPeriodResolver.DateRange range(LocalDate from, LocalDate to) {
        return new DashboardPeriodResolver.DateRange(from, to);
    }
}
