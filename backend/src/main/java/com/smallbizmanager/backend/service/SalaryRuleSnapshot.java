package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.util.Map;

import com.smallbizmanager.backend.enums.Region;
import com.smallbizmanager.backend.enums.SalaryRuleKey;

// Tập quy tắc đang hiệu lực tại 1 ngày, nạp 1 lần cho cả bảng lương để tránh N+1.
// Key không có trong map thì dùng giá trị mặc định từ application.yaml.
public record SalaryRuleSnapshot(Map<SalaryRuleKey, BigDecimal> values) {

    public SalaryRuleSnapshot {
        values = values == null ? Map.of() : Map.copyOf(values);
    }

    public static SalaryRuleSnapshot empty() {
        return new SalaryRuleSnapshot(Map.of());
    }

    public BigDecimal value(SalaryRuleKey key, BigDecimal fallback) {
        return values.getOrDefault(key, fallback);
    }

    public int intValue(SalaryRuleKey key, int fallback) {
        BigDecimal value = values.get(key);
        return value == null ? fallback : value.intValueExact();
    }

    public BigDecimal minimumWage(Region region, BigDecimal fallback) {
        return value(SalaryRuleKey.minimumWageOf(region), fallback);
    }
}
