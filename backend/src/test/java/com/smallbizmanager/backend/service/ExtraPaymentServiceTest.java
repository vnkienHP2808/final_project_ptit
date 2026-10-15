package com.smallbizmanager.backend.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.smallbizmanager.backend.dto.request.AdvanceRequest;
import com.smallbizmanager.backend.dto.request.BonusRequest;
import com.smallbizmanager.backend.dto.request.BhtnHistoryRequest;
import com.smallbizmanager.backend.dto.request.RevenueRecordRequest;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.enums.BonusType;
import com.smallbizmanager.backend.enums.PayBasis;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.BhtnHistoryRepository;
import com.smallbizmanager.backend.repository.BonusRepository;
import com.smallbizmanager.backend.repository.EmployeeAdvanceRepository;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.RevenueRecordRepository;

@ExtendWith(MockitoExtension.class)
class ExtraPaymentServiceTest {

    @Mock
    RevenueRecordRepository revenueRecordRepository;
    @Mock
    EmployeeAdvanceRepository advanceRepository;
    @Mock
    BonusRepository bonusRepository;
    @Mock
    BhtnHistoryRepository bhtnHistoryRepository;
    @Mock
    EmployeeRepository employeeRepository;

    @Mock
    PayrollService payrollService;

    @InjectMocks
    RevenueService revenueService;
    @InjectMocks
    AdvanceService advanceService;
    @InjectMocks
    BonusService bonusService;
    @InjectMocks
    BhtnHistoryService bhtnHistoryService;

    private static Employee employee(PayBasis basis) {
        Employee e = new Employee();
        e.setId(1L);
        e.setCode("NV-00001");
        e.setFullName("Nguyen Van A");
        e.setPayBasis(basis);
        return e;
    }

    @Test
    void revenue_WrongBasisRejected() {
        when(employeeRepository.findById(1L)).thenReturn(Optional.of(employee(PayBasis.MONTHLY)));

        assertThatThrownBy(() -> revenueService.upsert(
                new RevenueRecordRequest(1L, LocalDate.of(2026, 9, 10), new BigDecimal("50000000"))))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("NOT_REVENUE_EMPLOYEE"));
    }

    @Test
    void revenue_NegativeRejected() {
        when(employeeRepository.findById(1L)).thenReturn(Optional.of(employee(PayBasis.REVENUE)));

        assertThatThrownBy(() -> revenueService.upsert(
                new RevenueRecordRequest(1L, LocalDate.of(2026, 9, 10), new BigDecimal("-1"))))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("INVALID_REVENUE"));
    }

    @Test
    void advance_ZeroRejected() {
        when(employeeRepository.findById(1L)).thenReturn(Optional.of(employee(PayBasis.MONTHLY)));

        assertThatThrownBy(() -> advanceService.create(
                new AdvanceRequest(1L, "2026-09", BigDecimal.ZERO, null)))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("INVALID_ADVANCE"));
    }

    @Test
    void advance_Saved() {
        when(employeeRepository.findById(1L)).thenReturn(Optional.of(employee(PayBasis.MONTHLY)));
        when(advanceRepository.save(any())).thenAnswer(inv -> inv.getArgument(0));

        var res = advanceService.create(new AdvanceRequest(1L, "2026-09", new BigDecimal("2000000"), "Ung luong"));

        assertThat(res.amount()).isEqualByComparingTo(new BigDecimal("2000000"));
        assertThat(res.period()).isEqualTo("2026-09");
    }

    @Test
    void bonus_SavedWithType() {
        when(employeeRepository.findById(1L)).thenReturn(Optional.of(employee(PayBasis.MONTHLY)));
        when(bonusRepository.save(any())).thenAnswer(inv -> inv.getArgument(0));

        var res = bonusService.create(
                new BonusRequest(1L, "2026-12", BonusType.MONTH13, new BigDecimal("6000000"), "Thuong T13"));

        assertThat(res.bonusType()).isEqualTo(BonusType.MONTH13);
        assertThat(res.amount()).isEqualByComparingTo(new BigDecimal("6000000"));
    }

    @Test
    void bonus_BlockedWhenPeriodFinalized() {
        // Kỳ đã chốt: không nhận thưởng mới (tránh ghi rồi rớt khỏi bảng đã chốt)
        when(employeeRepository.findById(1L)).thenReturn(Optional.of(employee(PayBasis.MONTHLY)));
        doThrow(new AppException("PAYROLL_ALREADY_FINALIZED", "chốt", org.springframework.http.HttpStatus.CONFLICT))
                .when(payrollService).requirePeriodEditable("2026-12");

        assertThatThrownBy(() -> bonusService.create(
                new BonusRequest(1L, "2026-12", BonusType.TET, new BigDecimal("1000000"), null)))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("PAYROLL_ALREADY_FINALIZED"));
    }

    @Test
    void bonus_ZeroRejected() {
        when(employeeRepository.findById(1L)).thenReturn(Optional.of(employee(PayBasis.MONTHLY)));

        assertThatThrownBy(() -> bonusService.create(
                new BonusRequest(1L, "2026-12", BonusType.TET, BigDecimal.ZERO, null)))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("INVALID_BONUS"));
    }

    @Test
    void bhtnHistory_UpsertAndOverwrite() {
        when(employeeRepository.findById(1L)).thenReturn(Optional.of(employee(PayBasis.MONTHLY)));
        when(bhtnHistoryRepository.findByEmployeeIdAndPeriod(1L, "2026-01"))
                .thenReturn(Optional.empty());
        when(bhtnHistoryRepository.save(any())).thenAnswer(inv -> inv.getArgument(0));

        var res = bhtnHistoryService.upsert(
                new BhtnHistoryRequest(1L, "2026-01", new BigDecimal("60000"), "Truy thu"));

        assertThat(res.period()).isEqualTo("2026-01");
        assertThat(res.amount()).isEqualByComparingTo(new BigDecimal("60000"));
    }

    @Test
    void bhtnHistory_NegativeRejected() {
        when(employeeRepository.findById(1L)).thenReturn(Optional.of(employee(PayBasis.MONTHLY)));

        assertThatThrownBy(() -> bhtnHistoryService.upsert(
                new BhtnHistoryRequest(1L, "2026-01", new BigDecimal("-1"), null)))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("INVALID_BHTN_AMOUNT"));
    }
}
