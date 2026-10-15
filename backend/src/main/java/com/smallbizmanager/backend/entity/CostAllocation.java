package com.smallbizmanager.backend.entity;

import java.math.BigDecimal;
import java.time.Instant;

import org.hibernate.annotations.CreationTimestamp;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;
import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

// Tỉ lệ phân bổ chi phí lương của 1 phòng ban cho từng đối tượng tập hợp
// (tài khoản chi phí 622/641/642, mã vụ việc/dự án...): tổng mỗi phòng ≤ 100%,
// phần còn lại hạch toán chung không phân bổ
@Entity
@Table(name = "cost_allocations", uniqueConstraints = {
        @UniqueConstraint(name = "uq_alloc_dept_object", columnNames = {"department", "cost_object"})
})
@Getter
@Setter
@NoArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class CostAllocation {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;

    @Column(name = "department", length = 100, nullable = false)
    @NotNull
    @NotBlank(message = "Phòng ban không được để trống")
    @Size(max = 100, message = "Phòng ban tối đa 100 ký tự")
    String department;

    @Column(name = "cost_object", length = 100, nullable = false)
    @NotNull
    @NotBlank(message = "Đối tượng tập hợp không được để trống")
    @Size(max = 100, message = "Đối tượng tập hợp tối đa 100 ký tự")
    String costObject;

    // Tỉ lệ % (0–100]
    @Column(name = "percent", precision = 5, scale = 2, nullable = false)
    @NotNull
    @DecimalMin(value = "0", inclusive = false, message = "Tỉ lệ phải lớn hơn 0")
    @DecimalMax(value = "100", message = "Tỉ lệ tối đa 100%")
    BigDecimal percent;

    @Column(name = "note", length = 500)
    String note;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false)
    Instant createdAt;
}
