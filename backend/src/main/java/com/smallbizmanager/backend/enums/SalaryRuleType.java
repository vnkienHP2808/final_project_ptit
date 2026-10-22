package com.smallbizmanager.backend.enums;

// Nhóm quy tắc lương. Giá trị cụ thể nằm ở bảng salary_rules, có hiệu lực theo ngày;
// key nào không có dòng hiệu lực thì lấy mặc định trong application.yaml -> payroll.*
public enum SalaryRuleType {

    MINIMUM_WAGE,
    INSURANCE,
    TAX,
    OVERTIME,
    WORK
}
