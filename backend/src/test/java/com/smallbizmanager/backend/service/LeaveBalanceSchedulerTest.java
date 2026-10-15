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
    void entitlement_CountsFullYears() {
        // Vào 15/12/2021 → 01/01/2026 mới đủ 4 năm 17 ngày: 12 ngày (năm lịch
        // cho 5 năm sẽ cộng oan thành 13)
        Employee late = new Employee();
        late.setStartDate(LocalDate.of(2021, 12, 15));

        assertThat(LeaveBalanceScheduler.entitlement(late, LocalDate.of(2026, 1, 1))).isEqualTo(12);
    }

    @Test
    void resetForYear_MidYearHireProRata() {
        // Vào tháng 3 năm tính (kể cả hồ sơ tạo trước ngày vào): 13 − 3 = 10 ngày,
        // không cho tròn 12 như người làm cả năm
        Employee e = new Employee();
        e.setStartDate(LocalDate.of(2026, 3, 10));
        e.setLeaveBalance(BigDecimal.ZERO);
        when(employeeRepository.findByIsDeletedFalse()).thenReturn(List.of(e));

        assertThat(scheduler.resetForYear(2026)).isEqualTo(1);
        assertThat(e.getLeaveBalance()).isEqualByComparingTo(new BigDecimal("10"));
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
