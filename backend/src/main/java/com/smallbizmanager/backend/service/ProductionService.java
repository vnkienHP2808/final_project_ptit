package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.YearMonth;
import java.time.format.DateTimeParseException;
import java.util.List;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.request.ProductionRecordRequest;
import com.smallbizmanager.backend.dto.response.ProductionRecordResponse;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.entity.ProductionRecord;
import com.smallbizmanager.backend.enums.PayBasis;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.ProductionRecordRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// Nhập sản lượng cho NV hưởng lương sản phẩm/khoán (ghi đè theo bộ NV–ngày–mã)
@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class ProductionService {

    ProductionRecordRepository productionRecordRepository;
    EmployeeRepository employeeRepository;
    PayrollService payrollService;

    @Transactional
    public ProductionRecordResponse upsert(ProductionRecordRequest request) {
        Employee employee = employeeRepository.findById(request.employeeId())
                .filter(e -> !Boolean.TRUE.equals(e.getIsDeleted()))
                .orElseThrow(() -> new AppException("EMPLOYEE_NOT_FOUND",
                        "Nhân viên không tồn tại", HttpStatus.NOT_FOUND));
        if (request.workDate() == null) {
            throw new AppException("WORK_DATE_REQUIRED",
                    "Vui lòng chọn ngày ghi nhận sản lượng", HttpStatus.BAD_REQUEST);
        }
        payrollService.requirePeriodEditable(
                YearMonth.from(request.workDate()).toString());
        if (employee.getPayBasis() != PayBasis.PIECE) {
            throw new AppException("NOT_PIECE_EMPLOYEE",
                    "Nhân viên %s không hưởng lương sản phẩm".formatted(employee.getCode()),
                    HttpStatus.BAD_REQUEST);
        }
        if (request.quantity() == null || request.quantity().signum() <= 0) {
            throw new AppException("INVALID_QUANTITY",
                    "Số lượng phải lớn hơn 0", HttpStatus.BAD_REQUEST);
        }
        ProductionRecord record = productionRecordRepository
                .findByEmployeeIdAndWorkDateAndItemCode(
                        employee.getId(), request.workDate(), request.itemCode().trim())
                .orElseGet(() -> {
                    ProductionRecord fresh = new ProductionRecord();
                    fresh.setEmployee(employee);
                    fresh.setWorkDate(request.workDate());
                    fresh.setItemCode(request.itemCode().trim());
                    return fresh;
                });
        record.setItemName(request.itemName());
        record.setQuantity(request.quantity());
        record.setUnitPrice(request.unitPrice());
        return toResponse(productionRecordRepository.save(record));
    }

    @Transactional(readOnly = true)
    public List<ProductionRecordResponse> listByMonth(Long employeeId, String monthParam) {
        YearMonth month = parseMonth(monthParam);
        return productionRecordRepository
                .findByEmployeeIdAndWorkDateBetweenOrderByWorkDateAscItemCodeAsc(
                        employeeId, month.atDay(1), month.atEndOfMonth())
                .stream().map(this::toResponse).toList();
    }

    @Transactional
    public void delete(Long id) {
        ProductionRecord record =
                productionRecordRepository.findById(id)
                        .orElseThrow(() -> new AppException("PRODUCTION_NOT_FOUND",
                                "Không tìm thấy dòng sản lượng", HttpStatus.NOT_FOUND));
        if (record.getWorkDate() != null) {
            payrollService.requirePeriodEditable(
                    YearMonth.from(record.getWorkDate()).toString());
        }
        productionRecordRepository.deleteById(id);
    }

    private ProductionRecordResponse toResponse(ProductionRecord record) {
        BigDecimal amount = orZero(record.getQuantity()).multiply(orZero(record.getUnitPrice()))
                .setScale(0, RoundingMode.HALF_UP);
        return new ProductionRecordResponse(
                record.getId(),
                record.getEmployee().getId(),
                record.getEmployee().getCode(),
                record.getEmployee().getFullName(),
                record.getWorkDate(),
                record.getItemCode(),
                record.getItemName(),
                orZero(record.getQuantity()),
                orZero(record.getUnitPrice()),
                amount);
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
