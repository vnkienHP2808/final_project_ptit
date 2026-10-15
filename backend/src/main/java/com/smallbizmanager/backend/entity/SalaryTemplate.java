package com.smallbizmanager.backend.entity;

import java.time.Instant;

import org.hibernate.annotations.CreationTimestamp;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

// Mẫu bảng lương (kiểu MISA): bộ khoản lương tùy chỉnh dùng chung cho 1 phòng ban
// hoặc toàn công ty; áp mẫu vào kỳ để sinh hàng loạt khoản tùy chỉnh từng người
@Entity
@Table(name = "salary_templates")
@Getter
@Setter
@NoArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class SalaryTemplate {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;

    @Column(name = "name", length = 200, nullable = false, unique = true)
    @NotNull
    @NotBlank(message = "Tên mẫu không được để trống")
    @Size(max = 200, message = "Tên mẫu tối đa 200 ký tự")
    String name;

    // null = áp dụng toàn công ty
    @Column(name = "department", length = 100)
    @Size(max = 100, message = "Phòng ban tối đa 100 ký tự")
    String department;

    @Column(name = "active", nullable = false)
    boolean active = true;

    @Column(name = "note", length = 500)
    @Size(max = 500, message = "Ghi chú tối đa 500 ký tự")
    String note;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false)
    Instant createdAt;
}
