package com.smallbizmanager.backend.entity;

import java.time.Instant;

import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UpdateTimestamp;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.validation.constraints.NotBlank;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

// thông tin chung của cửa hàng — chỉ 1 dòng
@Entity
@Table(name = "company_info")
@Getter
@Setter
@NoArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class CompanyInfo {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;

    @Column(name = "name", length = 255, nullable = false)
    @NotBlank(message = "Tên công ty không được để trống")
    String name;

    @Column(name = "tax_code", length = 20, nullable = false, unique = true)
    @NotBlank(message = "Mã số thuế không được để trống")
    String taxCode;

    @Column(name = "address", length = 500)
    String address;

    @Column(name = "phone", length = 20)
    String phone;

    @Column(name = "email", length = 100)
    String email;

    @Column(name = "bank_bin", length = 10)
    String bankBin;

    @Column(name = "bank_account_no", length = 30)
    String bankAccountNo;

    @Column(name = "bank_account_name", length = 100)
    String bankAccountName;

    // UC17: các thứ nghỉ hằng tuần cố định (Điều 111 BLLĐ 2019),
    // lưu dạng CSV tên DayOfWeek (VD "SATURDAY,SUNDAY"), mặc định nghỉ Chủ nhật
    @Column(name = "weekly_rest_days", length = 50, nullable = false)
    String weeklyRestDays = "SUNDAY";

    @CreationTimestamp
    @Column(name = "created_at", nullable = false)
    Instant createdAt;

    @UpdateTimestamp
    @Column(name = "updated_at", nullable = false)
    Instant updatedAt;
}
