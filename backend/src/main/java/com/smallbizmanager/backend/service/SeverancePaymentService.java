package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.List;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.request.SeverancePaymentRequest;
import com.smallbizmanager.backend.dto.response.SeverancePaymentResponse;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.entity.SeverancePayment;
import com.smallbizmanager.backend.enums.SeveranceType;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.SeverancePaymentRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// Sổ chi trợ cấp thôi/mất việc: lần tính sau trừ thời gian đã hưởng (Đ46–Đ47)
@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class SeverancePaymentService {

    SeverancePaymentRepository severancePaymentRepository;
    EmployeeRepository employeeRepository;

    @Transactional
    public SeverancePaymentResponse create(SeverancePaymentRequest request) {
        Employee employee = employeeRepository.findById(request.employeeId())
                .filter(e -> !Boolean.TRUE.equals(e.getIsDeleted()))
                .orElseThrow(() -> new AppException("EMPLOYEE_NOT_FOUND",
                        "Nhân viên không tồn tại", HttpStatus.NOT_FOUND));
        if (request.coveredMonths() == null || request.coveredMonths() < 0) {
            throw new AppException("INVALID_COVERED_MONTHS",
                    "Số tháng đã tính không được âm", HttpStatus.BAD_REQUEST);
        }
        if (request.amount() == null || request.amount().signum() < 0) {
            throw new AppException("INVALID_SEVERANCE_AMOUNT",
                    "Tiền trợ cấp không được âm", HttpStatus.BAD_REQUEST);
        }
        if (request.paidDate() == null
                || (employee.getStartDate() != null && request.paidDate().isBefore(employee.getStartDate()))) {
            throw new AppException("INVALID_PAID_DATE",
                    "Ngày chi phải sau hoặc bằng ngày vào làm", HttpStatus.BAD_REQUEST);
        }
        SeverancePayment payment = new SeverancePayment();
        payment.setEmployee(employee);
        payment.setBenefitType(
                request.benefitType() == null ? SeveranceType.SEVERANCE : request.benefitType());
        payment.setPaidDate(request.paidDate());
        payment.setCoveredMonths(request.coveredMonths());
        payment.setAmount(request.amount());
        payment.setNote(request.note());
        return toResponse(severancePaymentRepository.save(payment));
    }

    @Transactional(readOnly = true)
    public List<SeverancePaymentResponse> listByEmployee(Long employeeId) {
        return severancePaymentRepository.findByEmployeeIdOrderByPaidDateAscIdAsc(employeeId)
                .stream().map(this::toResponse).toList();
    }

    @Transactional
    public void delete(Long id) {
        if (!severancePaymentRepository.existsById(id)) {
            throw new AppException("SEVERANCE_NOT_FOUND",
                    "Không tìm thấy lần chi trợ cấp", HttpStatus.NOT_FOUND);
        }
        severancePaymentRepository.deleteById(id);
    }

    private SeverancePaymentResponse toResponse(SeverancePayment payment) {
        return new SeverancePaymentResponse(
                payment.getId(),
                payment.getEmployee().getId(),
                payment.getEmployee().getCode(),
                payment.getEmployee().getFullName(),
                payment.getBenefitType(),
                payment.getPaidDate(),
                payment.getCoveredMonths(),
                orZero(payment.getAmount()).setScale(0, RoundingMode.HALF_UP),
                payment.getNote());
    }

    private BigDecimal orZero(BigDecimal value) {
        return value == null ? BigDecimal.ZERO : value;
    }
}
