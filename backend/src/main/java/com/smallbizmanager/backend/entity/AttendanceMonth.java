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
import lombok.AllArgsConstructor;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

// Ngày công chuẩn do người dùng nhập theo từng tháng (mặc định 26).
// Bảng lương lấy đây làm mẫu số chia lương ngày/giờ, thay vì fix cứng 26
// hay công thức động theo tháng. Tháng đã có lương APPROVED/PAID thì khóa.
@Entity
@Table(name = "attendance_months")
@Getter
@Setter
@AllArgsConstructor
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

    @CreationTimestamp
    @Column(name = "created_at", nullable = false)
    Instant createdAt;

    @UpdateTimestamp
    @Column(name = "updated_at", nullable = false)
    Instant updatedAt;
}
