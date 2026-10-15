package com.smallbizmanager.backend.enums;

// Hình thức trả lương (BLLĐ Đ90): tháng / giờ / ngày / sản phẩm / khoán / doanh thu / hệ số.
// Quyết định cách quy lương chính trong PayrollService; mọi hình thức đều
// quy ra tháng/giờ để kiểm tra sàn tối thiểu (NĐ 293 Đ4).
public enum PayBasis {
    MONTHLY,
    HOURLY,
    DAILY,
    PIECE,
    // Lương khoán: mức khoán (payRate) × % hoàn thành (% nhập theo kỳ)
    CONTRACT,
    // Lương doanh thu: lương cứng theo công + hoa hồng trên doanh số vượt chỉ tiêu
    REVENUE,
    // Lương hệ số: hệ số × lương cơ sở (hoặc tối thiểu vùng) — kiểu MISA hành chính sự nghiệp
    COEFFICIENT
}
