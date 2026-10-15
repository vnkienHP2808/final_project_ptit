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
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

// Khoản lương tùy chỉnh của 1 nhân viên trong 1 kỳ (từ mẫu áp vào hoặc nhập tự do):
// cộng vào thu nhập; khoản có cờ insurable cộng thêm vào căn cứ đóng BHXH
@Entity
@Table(name = "payroll_custom_items", uniqueConstraints = {
        @UniqueConstraint(name = "uq_custom_employee_period_code",
            columnNames = {"employee_id", "period", "code"})
})
@Getter
@Setter
@NoArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class PayrollCustomItem {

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

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "template_item_id")
    TemplateItem templateItem;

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

    @Column(name = "amount", precision = 15, scale = 2, nullable = false)
    @NotNull
    @DecimalMin(value = "0", inclusive = false, message = "Số tiền phải lớn hơn 0")
    BigDecimal amount;

    @Column(name = "taxable", nullable = false)
    boolean taxable = true;

    @Column(name = "insurable", nullable = false)
    boolean insurable = false;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false)
    Instant createdAt;
}
