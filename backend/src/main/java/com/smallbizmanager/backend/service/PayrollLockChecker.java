package com.smallbizmanager.backend.service;

import org.springframework.stereotype.Component;

import com.smallbizmanager.backend.repository.PayrollLockRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// Khóa chấm công suy từ bảng lương (thay cho bảng attendance_periods đã bỏ),
// theo contract chốt với UC19: period dạng yyyy-MM, tháng đã có dòng
// APPROVED/PAID thì không được sửa công/ngày công chuẩn.
@Component
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class PayrollLockChecker {

    PayrollLockRepository payrollLockRepository;

    public boolean isLocked(String period) {
        return payrollLockRepository.existsLockedPayroll(period);
    }
}
