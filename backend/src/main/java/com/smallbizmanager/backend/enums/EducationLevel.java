package com.smallbizmanager.backend.enums;

// Trình độ chuyên môn để đối chiếu thời gian thử việc tối đa (Đ25 BLLĐ):
// - Quản lý doanh nghiệp (isManager): tối đa 180 ngày (riêng, không theo trình độ)
// - Nghề trung cấp / công nhân kỹ thuật: 30 ngày
// - Trình độ cao đẳng trở lên: 60 ngày
// - Công việc khác: 6 ngày
public enum EducationLevel {
    UNIVERSITY,
    COLLEGE,
    VOCATIONAL,
    OTHER
}
