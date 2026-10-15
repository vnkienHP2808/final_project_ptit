package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.YearMonth;
import java.time.format.DateTimeParseException;
import java.util.List;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.request.BonusRequest;
import com.smallbizmanager.backend.dto.response.BonusResponse;
import com.smallbizmanager.backend.entity.Bonus;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.enums.BonusType;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.BonusRepository;
import com.smallbizmanager.backend.repository.EmployeeRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// Thưởng kỳ (tháng 13, Tết, lễ, hiệu quả): cộng vào tổng thu nhập chịu thuế TNCN,
// không tính vào căn cứ đóng BHXH
@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class BonusService {

    BonusRepository bonusRepository;
    EmployeeRepository employeeRepository;
    PayrollService payrollService;

    @Transactional
    public BonusResponse create(BonusRequest request) {
        Employee employee = employeeRepository.findById(request.employeeId())
                .filter(e -> !Boolean.TRUE.equals(e.getIsDeleted()))
                .orElseThrow(() -> new AppException("EMPLOYEE_NOT_FOUND",
                        "Nhân viên không tồn tại", HttpStatus.NOT_FOUND));
        if (request.amount() == null || request.amount().signum() <= 0) {
            throw new AppException("INVALID_BONUS",
                    "Tiền thưởng phải lớn hơn 0", HttpStatus.BAD_REQUEST);
        }
        YearMonth month = parseMonth(request.period());
        payrollService.requirePeriodEditable(month.toString());
        Bonus bonus = new Bonus();
        bonus.setEmployee(employee);
        bonus.setPeriod(month.toString());
        bonus.setBonusType(request.bonusType() == null ? BonusType.OTHER : request.bonusType());
        bonus.setAmount(request.amount());
        bonus.setNote(request.note());
        return toResponse(bonusRepository.save(bonus));
    }

    @Transactional(readOnly = true)
    public List<BonusResponse> listByPeriod(String period) {
        YearMonth month = parseMonth(period);
        return bonusRepository.findByPeriodOrderById(month.toString())
                .stream().map(this::toResponse).toList();
    }

    @Transactional
    public void delete(Long id) {
        Bonus bonus = bonusRepository.findById(id)
                .orElseThrow(() -> new AppException("BONUS_NOT_FOUND",
                        "Không tìm thấy khoản thưởng", HttpStatus.NOT_FOUND));
        payrollService.requirePeriodEditable(bonus.getPeriod());
        bonusRepository.deleteById(id);
    }

    private BonusResponse toResponse(Bonus bonus) {
        return new BonusResponse(
                bonus.getId(),
                bonus.getEmployee().getId(),
                bonus.getEmployee().getCode(),
                bonus.getEmployee().getFullName(),
                bonus.getPeriod(),
                bonus.getBonusType(),
                orZero(bonus.getAmount()).setScale(0, RoundingMode.HALF_UP),
                bonus.getNote());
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
