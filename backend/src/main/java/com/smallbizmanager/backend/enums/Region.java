package com.smallbizmanager.backend.enums;

// Vùng lương tối thiểu theo NĐ 293/2025/NĐ-CP (hiệu lực 01/01/2026):
// mức tiền cụ thể nằm trong application.yaml -> payroll.minimum-wages.
// App trả lương theo tháng nên chỉ dùng mức tháng (không dùng mức giờ).
public enum Region {

    I,
    II,
    III,
    IV
}
