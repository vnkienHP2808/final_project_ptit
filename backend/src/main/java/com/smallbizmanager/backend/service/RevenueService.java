package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.YearMonth;
import java.time.format.DateTimeParseException;
import java.util.List;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.request.RevenueRecordRequest;
import com.smallbizmanager.backend.dto.response.RevenueRecordResponse;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.entity.RevenueRecord;
import com.smallbizmanager.backend.enums.PayBasis;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.RevenueRecordRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// Nhập doanh số cho NV hưởng lương doanh thu (ghi đè theo cặp NV–ngày)
@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class RevenueService {

    RevenueRecordRepository revenueRecordRepository;
    EmployeeRepository employeeRepository;
    PayrollService payrollService;

    @Transactional
    public RevenueRecordResponse upsert(RevenueRecordRequest request) {
        Employee employee = employeeRepository.findById(request.employeeId())
                .filter(e -> !Boolean.TRUE.equals(e.getIsDeleted()))
                .orElseThrow(() -> new AppException("EMPLOYEE_NOT_FOUND",
                        "Nhân viên không tồn tại", HttpStatus.NOT_FOUND));
        if (request.workDate() == null) {
            throw new AppException("WORK_DATE_REQUIRED",
                    "Vui lòng chọn ngày ghi nhận doanh số", HttpStatus.BAD_REQUEST);
        }
        payrollService.requirePeriodEditable(
                YearMonth.from(request.workDate()).toString());
        if (employee.getPayBasis() != PayBasis.REVENUE) {
            throw new AppException("NOT_REVENUE_EMPLOYEE",
                    "Nhân viên %s không hưởng lương theo doanh thu".formatted(employee.getCode()),
                    HttpStatus.BAD_REQUEST);
        }
        if (request.amount() == null || request.amount().signum() < 0) {
            throw new AppException("INVALID_REVENUE",
                    "Doanh số không được âm", HttpStatus.BAD_REQUEST);
        }
        RevenueRecord record = revenueRecordRepository
                .findByEmployeeIdAndWorkDate(employee.getId(), request.workDate())
                .orElseGet(() -> {
                    RevenueRecord fresh = new RevenueRecord();
                    fresh.setEmployee(employee);
                    fresh.setWorkDate(request.workDate());
                    return fresh;
                });
        record.setAmount(request.amount());
        return toResponse(revenueRecordRepository.save(record));
    }

    @Transactional(readOnly = true)
    public List<RevenueRecordResponse> listByMonth(Long employeeId, String monthParam) {
        YearMonth month = parseMonth(monthParam);
        return revenueRecordRepository
                .findByEmployeeIdAndWorkDateBetweenOrderByWorkDateAsc(
                        employeeId, month.atDay(1), month.atEndOfMonth())
                .stream().map(this::toResponse).toList();
    }

    @Transactional
    public void delete(Long id) {
        RevenueRecord record = revenueRecordRepository.findById(id)
                .orElseThrow(() -> new AppException("REVENUE_NOT_FOUND",
                        "Không tìm thấy dòng doanh số", HttpStatus.NOT_FOUND));
        if (record.getWorkDate() != null) {
            payrollService.requirePeriodEditable(
                    YearMonth.from(record.getWorkDate()).toString());
        }
        revenueRecordRepository.deleteById(id);
    }

    private RevenueRecordResponse toResponse(RevenueRecord record) {
        return new RevenueRecordResponse(
                record.getId(),
                record.getEmployee().getId(),
                record.getEmployee().getCode(),
                record.getEmployee().getFullName(),
                record.getWorkDate(),
                orZero(record.getAmount()).setScale(0, RoundingMode.HALF_UP));
    }

    private YearMonth parseMonth(String monthParam) {
        if (monthParam == null || monthParam.isBlank()) {
            throw new AppException("MONTH_REQUIRED", "Vui lòng chọn tháng", HttpStatus.BAD_REQUEST);
        }
        try {
            return YearMonth.parse(monthParam.trim());
        } catch (DateTimeParseException e) {
            throw new AppException("INVALID_MONTH",
                    "Tháng phải có định dạng yyyy-MM (ví dụ 2026-09)", HttpStatus.BAD_REQUEST);
        }
    }

    private BigDecimal orZero(BigDecimal value) {
        return value == null ? BigDecimal.ZERO : value;
    }
}
