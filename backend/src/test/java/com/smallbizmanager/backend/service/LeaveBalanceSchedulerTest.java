package com.smallbizmanager.backend.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.repository.EmployeeRepository;

@ExtendWith(MockitoExtension.class)
class LeaveBalanceSchedulerTest {

    @Mock
    EmployeeRepository employeeRepository;

    @InjectMocks
    LeaveBalanceScheduler scheduler;

    @Test
    void entitlement_AddsSeniorityEvery5Years() {
        // Vào 2019 → 2026 đủ 7 năm: 12 + 1 = 13; vào 2024: 12
        Employee veteran = new Employee();
        veteran.setStartDate(LocalDate.of(2019, 3, 1));
        Employee junior = new Employee();
        junior.setStartDate(LocalDate.of(2024, 1, 1));

        assertThat(LeaveBalanceScheduler.entitlement(veteran, LocalDate.of(2026, 1, 1))).isEqualTo(13);
        assertThat(LeaveBalanceScheduler.entitlement(junior, LocalDate.of(2026, 1, 1))).isEqualTo(12);
    }

    @Test
    void resetForYear_SetsBalances() {
        Employee e = new Employee();
        e.setStartDate(LocalDate.of(2019, 3, 1));
        e.setLeaveBalance(BigDecimal.ZERO);
        when(employeeRepository.findByIsDeletedFalse()).thenReturn(List.of(e));

        assertThat(scheduler.resetForYear(2026)).isEqualTo(1);
        assertThat(e.getLeaveBalance()).isEqualByComparingTo(new BigDecimal("13"));
    }
}
