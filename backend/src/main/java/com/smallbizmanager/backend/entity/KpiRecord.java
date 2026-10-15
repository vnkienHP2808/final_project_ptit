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
import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

// Điểm đánh giá hiệu suất (KPI) theo nhân viên-tháng: quy ra thưởng KPI cộng vào
// thu nhập chịu thuế cùng kỳ (không đóng BHXH). Chưa nhập tiền thì tự tính theo
// đơn giá điểm toàn công ty (quy tắc KPI_UNIT) nhân với điểm.
@Entity
@Table(name = "kpi_records", uniqueConstraints = {
        @UniqueConstraint(name = "uq_kpi_employee_period", columnNames = {"employee_id", "period"})
})
@Getter
@Setter
@NoArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class KpiRecord {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "employee_id", nullable = false)
    Employee employee;

    @Column(name = "period", length = 7, nullable = false)
    @NotNull
    @Pattern(regexp = "^[0-9]{4}-(0[1-9]|1[0-2])$", message = "Kỳ phải có định dạng yyyy-MM")
    String period;

    // Điểm KPI 0–100
    @Column(name = "score", precision = 5, scale = 2, nullable = false)
    @NotNull
    @DecimalMin(value = "0", message = "Điểm KPI phải từ 0 đến 100")
    @DecimalMax(value = "100", message = "Điểm KPI phải từ 0 đến 100")
    BigDecimal score = BigDecimal.ZERO;

    // Tiền thưởng KPI; null = tự tính điểm × đơn giá điểm (KPI_UNIT)
    @Column(name = "amount", precision = 15, scale = 2)
    BigDecimal amount;

    @Column(name = "note", length = 500)
    String note;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false)
    Instant createdAt;
}
