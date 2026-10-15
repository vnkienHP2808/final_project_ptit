package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.YearMonth;
import java.time.format.DateTimeParseException;
import java.util.List;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.request.AdvanceRequest;
import com.smallbizmanager.backend.dto.response.AdvanceResponse;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.entity.EmployeeAdvance;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.EmployeeAdvanceRepository;
import com.smallbizmanager.backend.repository.EmployeeRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// Tạm ứng lương trong kỳ: quyết toán trừ vào thực nhận cùng kỳ,
// không tính thuế TNCN/BHXH trên khoản ứng
@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class AdvanceService {

    EmployeeAdvanceRepository advanceRepository;
    EmployeeRepository employeeRepository;
    PayrollService payrollService;

    @Transactional
    public AdvanceResponse create(AdvanceRequest request) {
        Employee employee = employeeRepository.findById(request.employeeId())
                .filter(e -> !Boolean.TRUE.equals(e.getIsDeleted()))
                .orElseThrow(() -> new AppException("EMPLOYEE_NOT_FOUND",
                        "Nhân viên không tồn tại", HttpStatus.NOT_FOUND));
        if (request.amount() == null || request.amount().signum() <= 0) {
            throw new AppException("INVALID_ADVANCE",
                    "Tiền tạm ứng phải lớn hơn 0", HttpStatus.BAD_REQUEST);
        }
        YearMonth month = parseMonth(request.period());
        payrollService.requirePeriodEditable(month.toString());
        EmployeeAdvance advance = new EmployeeAdvance();
        advance.setEmployee(employee);
        advance.setPeriod(month.toString());
        advance.setAmount(request.amount());
        advance.setNote(request.note());
        return toResponse(advanceRepository.save(advance));
    }

    @Transactional(readOnly = true)
    public List<AdvanceResponse> listByPeriod(String period) {
        YearMonth month = parseMonth(period);
        return advanceRepository.findByPeriodOrderById(month.toString())
                .stream().map(this::toResponse).toList();
    }

    @Transactional
    public void delete(Long id) {
        EmployeeAdvance advance = advanceRepository.findById(id)
                .orElseThrow(() -> new AppException("ADVANCE_NOT_FOUND",
                        "Không tìm thấy khoản tạm ứng", HttpStatus.NOT_FOUND));
        payrollService.requirePeriodEditable(advance.getPeriod());
        advanceRepository.deleteById(id);
    }

    private AdvanceResponse toResponse(EmployeeAdvance advance) {
        return new AdvanceResponse(
                advance.getId(),
                advance.getEmployee().getId(),
                advance.getEmployee().getCode(),
                advance.getEmployee().getFullName(),
                advance.getPeriod(),
                orZero(advance.getAmount()).setScale(0, RoundingMode.HALF_UP),
                advance.getNote());
    }

    private YearMonth parseMonth(String monthParam) {
        if (monthParam == null || monthParam.isBlank()) {
            throw new AppException("MONTH_REQUIRED", "Vui lòng chọn kỳ", HttpStatus.BAD_REQUEST);
        }
        try {
            return YearMonth.parse(monthParam.trim());
        } catch (DateTimeParseException e) {
            throw new AppException("INVALID_MONTH",
                    "Kỳ phải có định dạng yyyy-MM (ví dụ 2026-09)", HttpStatus.BAD_REQUEST);
        }
    }

    private BigDecimal orZero(BigDecimal value) {
        return value == null ? BigDecimal.ZERO : value;
    }
}
