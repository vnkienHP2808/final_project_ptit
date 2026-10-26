package com.smallbizmanager.backend.enums;

// Đơn vị của giá trị quy tắc, dùng để validate khoảng giá trị hợp lệ.
public enum SalaryRuleUnit {

    // tiền Việt Nam đồng
    VND,
    // tỷ lệ thập phân: 0.095 = 9,5%
    RATE,
    // hệ số nhân: 1.5 = 150%
    MULTIPLIER,
    // số ngày
    DAYS,
    // số giờ
    HOURS
}
