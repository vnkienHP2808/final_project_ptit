package com.smallbizmanager.backend.entity;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalTime;

import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UpdateTimestamp;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import lombok.AccessLevel;
import lombok.AllArgsConstructor;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

@Entity
@Table(name = "work_shifts")
@Getter
@Setter
@AllArgsConstructor
@NoArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class WorkShift {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;

    @Column(name = "name", length = 100, nullable = false)
    String name;

    @Column(name = "work_start", nullable = false)
    LocalTime workStart;

    @Column(name = "work_end", nullable = false)
    LocalTime workEnd;

    @Column(name = "lunch_start")
    LocalTime lunchStart;

    @Column(name = "lunch_end")
    LocalTime lunchEnd;

    @Column(name = "standard_hours", precision = 4, scale = 2, nullable = false)
    BigDecimal standardHours = new BigDecimal("7.5");

    @Column(name = "half_day_hours", precision = 4, scale = 2, nullable = false)
    BigDecimal halfDayHours = new BigDecimal("4");

    @Column(name = "grace_late_minutes", nullable = false)
    int graceLateMinutes = 10;

    @Column(name = "ot_min_minutes", nullable = false)
    int otMinMinutes = 30;

    @Column(name = "is_default", nullable = false)
    boolean defaultShift;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false)
    Instant createdAt;

    @UpdateTimestamp
    @Column(name = "updated_at", nullable = false)
    Instant updatedAt;
}
