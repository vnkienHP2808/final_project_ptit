package com.smallbizmanager.backend.util;

import java.time.YearMonth;

import org.springframework.http.HttpStatus;

import com.smallbizmanager.backend.exception.AppException;

// Parse kỳ công dạng yyyy-MM dùng chung cho các service bảng công.
public final class MonthUtil {

    private MonthUtil() {
    }

    public static YearMonth parseMonth(String month) {
        if (month == null || month.isBlank()) {
            throw new AppException("MONTH_REQUIRED", "Vui lòng chọn tháng chấm công", HttpStatus.BAD_REQUEST);
        }
        try {
            return YearMonth.parse(month.trim());
        } catch (Exception e) {
            throw new AppException("INVALID_MONTH",
                    "Kỳ công phải có định dạng yyyy-MM (ví dụ 2026-09)", HttpStatus.BAD_REQUEST);
        }
    }
}
