package com.smallbizmanager.backend.service;

import java.time.DayOfWeek;
import java.time.LocalDate;
import java.time.YearMonth;
import java.time.temporal.ChronoUnit;
import java.time.temporal.TemporalAdjusters;

import org.springframework.http.HttpStatus;

import com.smallbizmanager.backend.enums.DashboardPeriod;
import com.smallbizmanager.backend.exception.AppException;

public final class DashboardPeriodResolver {

    static final int MAX_RANGE_DAYS = 366; // khoảng ngày tự chọn tối đa

    private DashboardPeriodResolver() {
    }

    public record DateRange(LocalDate from, LocalDate to) {
        public long days() {
            return ChronoUnit.DAYS.between(from, to) + 1;
        }
    }

    public static DateRange resolveRange(DashboardPeriod period, LocalDate today, LocalDate customFrom, LocalDate customTo) {
        return switch (period) {
            case TODAY -> new DateRange(today, today);
            case YESTERDAY -> new DateRange(today.minusDays(1), today.minusDays(1));
            case THIS_WEEK -> new DateRange(startOfWeek(today), today);
            case LAST_WEEK -> {
                LocalDate monday = startOfWeek(today).minusWeeks(1);
                yield new DateRange(monday, monday.plusDays(6));
            }
            case THIS_MONTH -> new DateRange(today.withDayOfMonth(1), today);
            case LAST_MONTH -> {
                YearMonth month = YearMonth.from(today).minusMonths(1);
                yield new DateRange(month.atDay(1), month.atEndOfMonth());
            }
            case THIS_QUARTER -> new DateRange(startOfQuarter(today), today);
            case LAST_QUARTER -> {
                LocalDate start = startOfQuarter(today).minusMonths(3);
                yield new DateRange(start, start.plusMonths(3).minusDays(1));
            }
            case THIS_YEAR -> new DateRange(LocalDate.of(today.getYear(), 1, 1), today);
            case LAST_YEAR -> new DateRange(
                    LocalDate.of(today.getYear() - 1, 1, 1), LocalDate.of(today.getYear() - 1, 12, 31));
            case CUSTOM -> resolveCustomRange(customFrom, customTo, today);
        };
    }

    public static DateRange previousRange(DashboardPeriod period, DateRange range) {
        return switch (period) {
            case TODAY, YESTERDAY -> shiftDays(range, 1);
            case THIS_WEEK, LAST_WEEK -> shiftDays(range, 7);
            case THIS_MONTH, LAST_MONTH -> shiftMonths(range, 1);
            case THIS_QUARTER, LAST_QUARTER -> shiftMonths(range, 3);
            case THIS_YEAR, LAST_YEAR -> shiftMonths(range, 12);
            case CUSTOM -> {
                LocalDate previousTo = range.from().minusDays(1);
                yield new DateRange(previousTo.minusDays(range.days() - 1), previousTo);
            }
        };
    }

    private static LocalDate startOfWeek(LocalDate date) {
        return date.with(TemporalAdjusters.previousOrSame(DayOfWeek.MONDAY));
    }

    private static LocalDate startOfQuarter(LocalDate date) {
        return LocalDate.of(date.getYear(), date.getMonth().firstMonthOfQuarter(), 1);
    }

    private static DateRange resolveCustomRange(LocalDate from, LocalDate to, LocalDate today) {
        if (from == null || to == null) {
            throw new AppException(
                    "INVALID_DATE_RANGE", "Vui lòng chọn ngày bắt đầu và ngày kết thúc", HttpStatus.BAD_REQUEST);
        }
        if (from.isAfter(to)) {
            throw new AppException(
                    "INVALID_DATE_RANGE", "Ngày bắt đầu không được sau ngày kết thúc", HttpStatus.BAD_REQUEST);
        }
        if (from.isAfter(today)) {
            throw new AppException(
                    "INVALID_DATE_RANGE", "Ngày bắt đầu không được ở tương lai", HttpStatus.BAD_REQUEST);
        }
        LocalDate end = to.isAfter(today) ? today : to;
        if (ChronoUnit.DAYS.between(from, end) + 1 > MAX_RANGE_DAYS) {
            throw new AppException(
                    "INVALID_DATE_RANGE", "Khoảng thời gian tối đa " + MAX_RANGE_DAYS + " ngày", HttpStatus.BAD_REQUEST);
        }
        return new DateRange(from, end);
    }

    private static DateRange shiftDays(DateRange range, int days) {
        return new DateRange(range.from().minusDays(days), range.to().minusDays(days));
    }

    private static DateRange shiftMonths(DateRange range, int months) {
        YearMonth endMonth = YearMonth.from(range.to());
        LocalDate previousTo = range.to().equals(endMonth.atEndOfMonth())
                ? endMonth.minusMonths(months).atEndOfMonth()
                : range.to().minusMonths(months);
        return new DateRange(range.from().minusMonths(months), previousTo);
    }
}