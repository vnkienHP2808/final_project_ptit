package com.smallbizmanager.backend.entity;

import java.math.BigDecimal;
import java.time.LocalDate;

import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UpdateTimestamp;

import java.time.Instant;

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
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

// Sản lượng của NV hưởng lương sản phẩm/khoán: 1 dòng = 1 mã sản phẩm/công việc
// trong 1 ngày. Tổng tiền tháng = SUM(số lượng × đơn giá).
@Entity
@Table(name = "production_records", uniqueConstraints = {
        @UniqueConstraint(name = "uq_production_employee_date_item",
                columnNames = {"employee_id", "work_date", "item_code"})
})
@Getter
@Setter
@NoArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class ProductionRecord {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "employee_id", nullable = false)
    Employee employee;

    @Column(name = "work_date", nullable = false)
    @NotNull(message = "Ngày sản xuất không được để trống")
    LocalDate workDate;

    @Column(name = "item_code", length = 50, nullable = false)
    @NotBlank(message = "Mã sản phẩm/công việc không được để trống")
    String itemCode;

    @Column(name = "item_name", length = 255)
    String itemName;

    @Column(name = "quantity", precision = 15, scale = 3, nullable = false)
    @NotNull
    @DecimalMin(value = "0", message = "Số lượng không được âm")
    BigDecimal quantity = BigDecimal.ZERO;

    @Column(name = "unit_price", precision = 15, scale = 2, nullable = false)
    @NotNull
    @DecimalMin(value = "0", message = "Đơn giá không được âm")
    BigDecimal unitPrice = BigDecimal.ZERO;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false)
    Instant createdAt;

    @UpdateTimestamp
    @Column(name = "updated_at", nullable = false)
    Instant updatedAt;
}
