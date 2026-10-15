package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;

import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.repository.EmployeeRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import lombok.extern.slf4j.Slf4j;

// Chốt quỹ phép năm vào đầu mỗi năm: 12 ngày + 1 ngày cho mỗi 5 năm thâm niên
// (Đ113–Đ114 BLLĐ). Số dư năm cũ không cộng dồn.
@Component
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
@Slf4j
public class LeaveBalanceScheduler {

    EmployeeRepository employeeRepository;

    // 0h ngày 01/01 hằng năm
    @org.springframework.scheduling.annotation.Scheduled(cron = "0 0 0 1 1 *")
    public void scheduledReset() {
        resetForYear(LocalDate.now().getYear());
    }

    @Transactional
    public int resetForYear(int year) {
        LocalDate firstDay = LocalDate.of(year, 1, 1);
        List<Employee> employees = employeeRepository.findByIsDeletedFalse();
        for (Employee employee : employees) {
            // Người vào làm trong năm tính theo tỉ lệ tháng còn lại (như lúc tạo),
            // không cho tròn 12 ngày
            int days = employee.getStartDate() != null && employee.getStartDate().getYear() == year
                    ? EmployeeService.proRataLeave(employee.getStartDate())
                    : entitlement(employee, firstDay);
            employee.setLeaveBalance(BigDecimal.valueOf(days));
        }
        employeeRepository.saveAll(employees);
        log.info("Đã chốt quỹ phép năm {} cho {} nhân viên", year, employees.size());
        return employees.size();
    }

    // Phép năm được hưởng: 12 ngày + thâm niên ĐỦ mỗi 5 năm cộng 1 ngày (Đ114:
    // "cứ đủ 05 năm"). Tính đủ năm công tác (trừ năm lịch) để không cộng sớm
    // tới 11 tháng cho người vào cuối năm.
    static int entitlement(Employee employee, LocalDate at) {
        long years = 0;
        if (employee.getStartDate() != null && !employee.getStartDate().isAfter(at)) {
            years = java.time.temporal.ChronoUnit.YEARS.between(employee.getStartDate(), at);
        }
        return 12 + (int) (years / 5);
    }
}
