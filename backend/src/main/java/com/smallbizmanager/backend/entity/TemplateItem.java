package com.smallbizmanager.backend.entity;

import java.math.BigDecimal;
import java.time.Instant;

import org.hibernate.annotations.CreationTimestamp;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

// Khoản lương trong mẫu: mã + tên + số tiền mặc định + cờ chịu thuế/đóng BHXH
@Entity
@Table(name = "template_items", uniqueConstraints = {
        @UniqueConstraint(name = "uq_template_item_code", columnNames = {"template_id", "code"})
})
@Getter
@Setter
@NoArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class TemplateItem {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "template_id", nullable = false)
    SalaryTemplate template;

    @Column(name = "code", length = 50, nullable = false)
    @NotNull
    @NotBlank(message = "Mã khoản không được để trống")
    @Size(max = 50, message = "Mã khoản tối đa 50 ký tự")
    String code;

    @Column(name = "name", length = 200, nullable = false)
    @NotNull
    @NotBlank(message = "Tên khoản không được để trống")
    @Size(max = 200, message = "Tên khoản tối đa 200 ký tự")
    String name;

    @Column(name = "default_amount", precision = 15, scale = 2, nullable = false)
    @NotNull
    @DecimalMin(value = "0", message = "Số tiền mặc định không được âm")
    BigDecimal defaultAmount = BigDecimal.ZERO;

    // Có tính thuế TNCN không (mặc định có)
    @Column(name = "taxable", nullable = false)
    boolean taxable = true;

    // Có đóng BHXH không (mặc định không — QĐ 595)
    @Column(name = "insurable", nullable = false)
    boolean insurable = false;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false)
    Instant createdAt;
}
