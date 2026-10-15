package com.smallbizmanager.backend.entity;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;

import org.hibernate.annotations.CreationTimestamp;

import com.smallbizmanager.backend.enums.AttendanceStatus;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotNull;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

@Entity
@Table(
    name = "attendances",
    uniqueConstraints = @UniqueConstraint(name = "uq_attendances_employee_date", columnNames = {"employee_id", "work_date"})
)
@Getter
@Setter
@NoArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class Attendance {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "employee_id", nullable = false)
    Employee employee;

    @Column(name = "work_date", nullable = false)
    @NotNull(message = "Ngày làm việc không được để trống")
    LocalDate workDate;

    // số công trong ngày (1, 0.5...), ngày nghỉ phép = 0
    @Column(name = "work_amount", precision = 3, scale = 1, nullable = false)
    @NotNull
    @DecimalMin(value = "0", message = "Số công không được âm")
    BigDecimal workAmount = BigDecimal.ONE;

    @Column(name = "check_in")
    LocalTime checkIn;

    @Column(name = "check_out")
    LocalTime checkOut;

    @Column(name = "ot_hours", precision = 5, scale = 2, nullable = false)
    @NotNull
    @DecimalMin(value = "0", message = "Giờ tăng ca không được âm")
    BigDecimal otHours = BigDecimal.ZERO;

    // Giờ làm việc trong khung ban đêm 22h–6h (BLLĐ Đ98: +30%):
    // giờ thường ban đêm, tách riêng với giờ OT ban đêm bên dưới
    @Column(name = "night_hours", precision = 5, scale = 2, nullable = false)
    @NotNull
    @DecimalMin(value = "0", message = "Giờ làm đêm không được âm")
    BigDecimal nightHours = BigDecimal.ZERO;

    // Giờ tăng ca rơi vào khung ban đêm (là tập con của ot_hours, hưởng thêm 20%)
    @Column(name = "night_ot_hours", precision = 5, scale = 2, nullable = false)
    @NotNull
    @DecimalMin(value = "0", message = "Giờ tăng ca ban đêm không được âm")
    BigDecimal nightOtHours = BigDecimal.ZERO;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", length = 30, nullable = false)
    @NotNull(message = "Trạng thái chấm công không được để trống")
    AttendanceStatus status;

    // phút đi muộn/về sớm suy từ log quẹt (chỉ ghi nhận, không trừ công)
    @Column(name = "late_minutes", nullable = false)
    int lateMinutes;

    @Column(name = "early_leave_minutes", nullable = false)
    int earlyLeaveMinutes;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false)
    Instant createdAt;
}
