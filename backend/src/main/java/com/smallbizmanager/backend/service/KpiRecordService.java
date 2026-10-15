package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.time.YearMonth;
import java.util.Comparator;
import java.util.List;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.request.KpiRecordRequest;
import com.smallbizmanager.backend.dto.response.KpiRecordResponse;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.entity.KpiRecord;
import com.smallbizmanager.backend.entity.SalaryRule;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.KpiRecordRepository;
import com.smallbizmanager.backend.repository.SalaryRuleRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// Điểm KPI tháng: bỏ trống tiền thì tự tính điểm × đơn giá điểm toàn công ty
// (quy tắc CALC/KPI_UNIT); tiền KPI cộng vào thu nhập chịu thuế cùng kỳ
@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class KpiRecordService {

    KpiRecordRepository kpiRecordRepository;
    EmployeeRepository employeeRepository;
    SalaryRuleRepository salaryRuleRepository;
    PayrollService payrollService;

    @Transactional
    public KpiRecordResponse upsert(KpiRecordRequest request) {
        Employee employee = employeeRepository.findById(request.employeeId())
                .filter(e -> !Boolean.TRUE.equals(e.getIsDeleted()))
                .orElseThrow(() -> new AppException("EMPLOYEE_NOT_FOUND",
                        "Nhân viên không tồn tại", HttpStatus.NOT_FOUND));
        YearMonth month = parseMonth(request.period());
        payrollService.requirePeriodEditable(month.toString());
        if (request.score() == null || request.score().signum() < 0
                || request.score().compareTo(BigDecimal.valueOf(100)) > 0) {
            throw new AppException("INVALID_KPI_SCORE",
                    "Điểm KPI phải nằm trong khoảng 0–100", HttpStatus.BAD_REQUEST);
        }
        BigDecimal amount = request.amount();
        if (amount == null) {
            amount = request.score().multiply(kpiUnitAt(month.atEndOfMonth()));
        }
        if (amount.signum() < 0) {
            throw new AppException("INVALID_KPI_AMOUNT",
                    "Tiền thưởng KPI không được âm", HttpStatus.BAD_REQUEST);
        }
        KpiRecord record = kpiRecordRepository
                .findByEmployeeIdAndPeriod(employee.getId(), month.toString())
                .orElseGet(() -> {
                    KpiRecord fresh = new KpiRecord();
                    fresh.setEmployee(employee);
                    fresh.setPeriod(month.toString());
                    return fresh;
                });
        record.setScore(request.score());
        record.setAmount(amount);
        record.setNote(request.note());
        return toResponse(kpiRecordRepository.save(record));
    }

    @Transactional(readOnly = true)
    public List<KpiRecordResponse> listByPeriod(String period) {
        YearMonth month = parseMonth(period);
        return kpiRecordRepository.findByPeriodOrderById(month.toString())
                .stream().map(this::toResponse).toList();
    }

    @Transactional
    public void delete(Long id) {
        KpiRecord record = kpiRecordRepository.findById(id)
                .orElseThrow(() -> new AppException("KPI_NOT_FOUND",
                        "Không tìm thấy điểm KPI", HttpStatus.NOT_FOUND));
        payrollService.requirePeriodEditable(record.getPeriod());
        kpiRecordRepository.deleteById(id);
    }

    // Đơn giá điểm KPI hiệu lực tại ngày tính: lấy dòng hiệu lực muộn nhất
    // (không cộng dồn như phụ cấp — mỗi thời điểm chỉ 1 đơn giá)
    private BigDecimal kpiUnitAt(LocalDate at) {
        return salaryRuleRepository.findAll().stream()
                .filter(r -> "CALC".equals(r.getRuleType()) && "KPI_UNIT".equals(r.getRuleKey())
                        && !r.getEffectiveFrom().isAfter(at)
                        && (r.getEffectiveTo() == null || !r.getEffectiveTo().isBefore(at)))
                .max(Comparator.comparing(SalaryRule::getEffectiveFrom))
                .map(r -> r.getRuleValue())
                .orElse(BigDecimal.ZERO);
    }

    private KpiRecordResponse toResponse(KpiRecord record) {
        return new KpiRecordResponse(
                record.getId(),
                record.getEmployee().getId(),
                record.getEmployee().getCode(),
                record.getEmployee().getFullName(),
                record.getPeriod(),
                record.getScore(),
                orZero(record.getAmount()).setScale(0, RoundingMode.HALF_UP),
                record.getNote());
    }

    private YearMonth parseMonth(String monthParam) {
        if (monthParam == null || monthParam.isBlank()) {
            throw new AppException("MONTH_REQUIRED", "Vui lòng chọn kỳ", HttpStatus.BAD_REQUEST);
        }
        try {
            return YearMonth.parse(monthParam.trim());
        } catch (java.time.format.DateTimeParseException e) {
            throw new AppException("INVALID_MONTH",
                    "Kỳ phải có định dạng yyyy-MM (ví dụ 2026-09)", HttpStatus.BAD_REQUEST);
        }
    }

    private BigDecimal orZero(BigDecimal value) {
        return value == null ? BigDecimal.ZERO : value;
    }
}
