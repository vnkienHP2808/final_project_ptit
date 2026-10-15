package com.smallbizmanager.backend.entity;

import java.time.LocalDate;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

// Ngày nghỉ lễ, Tết hưởng nguyên lương (BLLĐ 2019 Đ112).
// Admin bổ sung mỗi năm; tính lương đếm ngày lễ trong kỳ làm công hưởng lương,
// đi làm vào ngày lễ tính hệ số riêng (Đ98).
@Entity
@Table(name = "public_holidays")
@Getter
@Setter
@NoArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class PublicHoliday {

    @Id
    @Column(name = "holiday_date", nullable = false)
    LocalDate holidayDate;

    @Column(name = "name", length = 200, nullable = false)
    String name;
}
