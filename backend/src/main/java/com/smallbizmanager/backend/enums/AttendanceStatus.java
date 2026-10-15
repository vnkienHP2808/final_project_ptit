package com.smallbizmanager.backend.enums;

public enum AttendanceStatus {
    PRESENT,
    ABSENT,
    LEAVE,
    HOLIDAY,
    // Ngừng việc do nguyên nhân khách quan (Đ99 BLLĐ): tính lương ngừng việc riêng,
    // không tính vắng, không trừ vào ngày nghỉ không lương xét miễn BH
    STOPPAGE
}
