package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.YearMonth;
import java.time.format.DateTimeParseException;
import java.util.List;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.request.BhtnHistoryRequest;
import com.smallbizmanager.backend.dto.response.BhtnHistoryResponse;
import com.smallbizmanager.backend.entity.BhtnHistory;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.BhtnHistoryRepository;
import com.smallbizmanager.backend.repository.EmployeeRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// Lịch sử đóng BHTN ngoài hệ thống (các tháng trước khi dùng phần mềm):
// tính trợ cấp thôi/mất việc phải trừ thời gian đã đóng BHTN (Đ46–Đ47,
// Đ8 NĐ 145/2020). Tháng trong hệ thống tra trực tiếp từ bảng lương.
@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class BhtnHistoryService {

    BhtnHistoryRepository bhtnHistoryRepository;
    EmployeeRepository employeeRepository;

    @Transactional
    public BhtnHistoryResponse upsert(BhtnHistoryRequest request) {
        Employee employee = employeeRepository.findById(request.employeeId())
                .filter(e -> !Boolean.TRUE.equals(e.getIsDeleted()))
                .orElseThrow(() -> new AppException("EMPLOYEE_NOT_FOUND",
                        "Nhân viên không tồn tại", HttpStatus.NOT_FOUND));
        if (request.amount() == null || request.amount().signum() < 0) {
            throw new AppException("INVALID_BHTN_AMOUNT",
                    "Tiền BHTN không được âm", HttpStatus.BAD_REQUEST);
        }
        YearMonth month = parseMonth(request.period());
        BhtnHistory history = bhtnHistoryRepository
                .findByEmployeeIdAndPeriod(employee.getId(), month.toString())
                .orElseGet(() -> {
                    BhtnHistory fresh = new BhtnHistory();
                    fresh.setEmployee(employee);
                    fresh.setPeriod(month.toString());
                    return fresh;
                });
        history.setAmount(request.amount());
        history.setNote(request.note());
        return toResponse(bhtnHistoryRepository.save(history));
    }

    @Transactional(readOnly = true)
    public List<BhtnHistoryResponse> listByEmployee(Long employeeId) {
        return bhtnHistoryRepository.findByEmployeeIdOrderByPeriodAsc(employeeId)
                .stream().map(this::toResponse).toList();
    }

    @Transactional
    public void delete(Long id) {
        if (!bhtnHistoryRepository.existsById(id)) {
            throw new AppException("BHTN_HISTORY_NOT_FOUND",
                    "Không tìm thấy dòng lịch sử đóng", HttpStatus.NOT_FOUND);
        }
        bhtnHistoryRepository.deleteById(id);
    }

    private BhtnHistoryResponse toResponse(BhtnHistory history) {
        return new BhtnHistoryResponse(
                history.getId(),
                history.getEmployee().getId(),
                history.getEmployee().getCode(),
                history.getEmployee().getFullName(),
                history.getPeriod(),
                orZero(history.getAmount()).setScale(0, RoundingMode.HALF_UP),
                history.getNote());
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
