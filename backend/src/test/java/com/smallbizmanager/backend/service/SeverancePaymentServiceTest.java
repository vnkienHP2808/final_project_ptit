package com.smallbizmanager.backend.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.smallbizmanager.backend.dto.request.SeverancePaymentRequest;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.enums.PayBasis;
import com.smallbizmanager.backend.enums.SeveranceType;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.SeverancePaymentRepository;

@ExtendWith(MockitoExtension.class)
class SeverancePaymentServiceTest {

    @Mock
    SeverancePaymentRepository severancePaymentRepository;
    @Mock
    EmployeeRepository employeeRepository;

    @InjectMocks
    SeverancePaymentService severancePaymentService;

    private static Employee employee() {
        Employee e = new Employee();
        e.setId(1L);
        e.setCode("NV-00001");
        e.setFullName("Nguyen Van A");
        e.setPayBasis(PayBasis.MONTHLY);
        e.setStartDate(LocalDate.of(2024, 1, 1));
        return e;
    }

    @Test
    void create_Saved() {
        when(employeeRepository.findById(1L)).thenReturn(Optional.of(employee()));
        when(severancePaymentRepository.save(any())).thenAnswer(inv -> inv.getArgument(0));

        var res = severancePaymentService.create(new SeverancePaymentRequest(
                1L, SeveranceType.SEVERANCE, LocalDate.of(2026, 9, 30), 12,
                new BigDecimal("3000000"), "Dot 1"));

        assertThat(res.coveredMonths()).isEqualTo(12);
        assertThat(res.amount()).isEqualByComparingTo(new BigDecimal("3000000"));
    }

    @Test
    void create_PaidBeforeStartRejected() {
        when(employeeRepository.findById(1L)).thenReturn(Optional.of(employee()));

        assertThatThrownBy(() -> severancePaymentService.create(new SeverancePaymentRequest(
                1L, SeveranceType.SEVERANCE, LocalDate.of(2023, 1, 1), 6,
                new BigDecimal("1000000"), null)))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("INVALID_PAID_DATE"));
    }
}
