package com.smallbizmanager.backend.enums;

import lombok.AccessLevel;
import lombok.Getter;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// Danh mục quy tắc lương được phép cấu hình.
// Key quyết định luôn type + unit + nhãn hiển thị, client chỉ gửi key và giá trị.
@Getter
@RequiredArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
public enum SalaryRuleKey {

    MINIMUM_WAGE_I(SalaryRuleType.MINIMUM_WAGE, SalaryRuleUnit.VND, "Lương tối thiểu vùng I"),
    MINIMUM_WAGE_II(SalaryRuleType.MINIMUM_WAGE, SalaryRuleUnit.VND, "Lương tối thiểu vùng II"),
    MINIMUM_WAGE_III(SalaryRuleType.MINIMUM_WAGE, SalaryRuleUnit.VND, "Lương tối thiểu vùng III"),
    MINIMUM_WAGE_IV(SalaryRuleType.MINIMUM_WAGE, SalaryRuleUnit.VND, "Lương tối thiểu vùng IV"),

    INSURANCE_BHXH_BHYT_RATE(SalaryRuleType.INSURANCE, SalaryRuleUnit.RATE,
            "Tỷ lệ NLĐ đóng BHXH + BHYT"),
    INSURANCE_BHTN_RATE(SalaryRuleType.INSURANCE, SalaryRuleUnit.RATE,
            "Tỷ lệ NLĐ đóng BHTN"),
    INSURANCE_FLOOR(SalaryRuleType.INSURANCE, SalaryRuleUnit.VND,
            "Sàn lương đóng bảo hiểm"),
    INSURANCE_BHXH_BHYT_CAP(SalaryRuleType.INSURANCE, SalaryRuleUnit.VND,
            "Trần lương đóng BHXH + BHYT"),
    INSURANCE_BHTN_CAP_MULTIPLIER(SalaryRuleType.INSURANCE, SalaryRuleUnit.MULTIPLIER,
            "Số lần lương tối thiểu vùng làm trần BHTN"),
    INSURANCE_UNPAID_DAYS_NO_INSURANCE(SalaryRuleType.INSURANCE, SalaryRuleUnit.DAYS,
            "Số ngày nghỉ không lương thì tháng đó không đóng BH"),

    TAX_SELF_DEDUCTION(SalaryRuleType.TAX, SalaryRuleUnit.VND,
            "Giảm trừ gia cảnh bản thân"),
    TAX_DEPENDENT_DEDUCTION(SalaryRuleType.TAX, SalaryRuleUnit.VND,
            "Giảm trừ gia cảnh mỗi người phụ thuộc"),
    TAX_PROBATION_THRESHOLD(SalaryRuleType.TAX, SalaryRuleUnit.VND,
            "Ngưỡng chi trả khấu trừ thuế thử việc"),
    TAX_PROBATION_RATE(SalaryRuleType.TAX, SalaryRuleUnit.RATE,
            "Tỷ lệ khấu trừ thuế thử việc"),
    TAX_MAX_OTHER_DEDUCTION_RATE(SalaryRuleType.TAX, SalaryRuleUnit.RATE,
            "Tỷ lệ khấu trừ khác tối đa"),

    OVERTIME_NORMAL_RATE(SalaryRuleType.OVERTIME, SalaryRuleUnit.MULTIPLIER,
            "Hệ số làm thêm ngày thường"),
    OVERTIME_WEEKLY_REST_RATE(SalaryRuleType.OVERTIME, SalaryRuleUnit.MULTIPLIER,
            "Hệ số làm thêm ngày nghỉ hằng tuần"),
    OVERTIME_HOLIDAY_RATE(SalaryRuleType.OVERTIME, SalaryRuleUnit.MULTIPLIER,
            "Hệ số làm thêm ngày lễ"),

    WORK_HOURS_PER_DAY(SalaryRuleType.WORK, SalaryRuleUnit.HOURS,
            "Số giờ của một ngày công");

    SalaryRuleType type;
    SalaryRuleUnit unit;
    String label;

    public static SalaryRuleKey minimumWageOf(Region region) {
        return switch (region) {
            case I -> MINIMUM_WAGE_I;
            case II -> MINIMUM_WAGE_II;
            case III -> MINIMUM_WAGE_III;
            case IV -> MINIMUM_WAGE_IV;
        };
    }
}
