package com.smallbizmanager.backend.enums;

// Loại ngày trong bảng công tháng:
// - NORMAL: ngày làm việc bình thường, không chấm thì tính vắng
// - WEEKLY_REST: ngày nghỉ hằng tuần theo cấu hình công ty (Điều 111 BLLĐ 2019),
//   không phải đi làm, không tính vắng, không cộng công
// - HOLIDAY: ngày lễ/Tết (Điều 112 BLLĐ 2019), nghỉ vẫn hưởng nguyên lương
//   nên luôn được tính 1 công cho mọi nhân viên đang làm
public enum DayType {
    NORMAL,
    WEEKLY_REST,
    HOLIDAY
}
