package com.smallbizmanager.backend.entity;

import java.time.Instant;

import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UpdateTimestamp;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

// Ngày công chuẩn của tháng. Mặc định tự tính = số ngày trong tháng - số ngày
// nghỉ hằng tuần theo cấu hình công ty (Điều 111 BLLĐ 2019); ngày lễ không trừ
// vì lễ vẫn được tính công hưởng nguyên lương (Điều 112 BLLĐ 2019).
// Người dùng vẫn có thể sửa tay đè lên giá trị tự tính.
// Bảng lương lấy đây làm mẫu số chia lương ngày/giờ; tháng đã có lương
// APPROVED/PAID thì khóa, không sửa.
// Lịch lễ/Tết của tháng lưu luôn ở đây dạng JSON [{date,name}] để không phải
// thêm bảng riêng; lễ vẫn được tính 1 công cho mọi NV đang làm.
@Entity
@Table(name = "attendance_months")
@Getter
@Setter
@NoArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class AttendanceMonth {

    @Id
    @Column(name = "period", length = 7)
    String period;

    @Column(name = "standard_days", nullable = false)
    @NotNull
    @Min(value = 1, message = "Ngày công chuẩn từ 1 đến 31")
    @Max(value = 31, message = "Ngày công chuẩn từ 1 đến 31")
    Integer standardDays = 26;

    @Column(name = "holidays_json", nullable = false, columnDefinition = "text")
    String holidaysJson = "[]";

    @CreationTimestamp
    @Column(name = "created_at", nullable = false)
    Instant createdAt;

    @UpdateTimestamp
    @Column(name = "updated_at", nullable = false)
    Instant updatedAt;
}
