package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.YearMonth;
import java.time.format.DateTimeParseException;
import java.util.List;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.request.PayrollCustomItemRequest;
import com.smallbizmanager.backend.dto.response.PayrollCustomItemResponse;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.entity.PayrollCustomItem;
import com.smallbizmanager.backend.entity.TemplateItem;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.PayrollCustomItemRepository;
import com.smallbizmanager.backend.repository.TemplateItemRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// Khoản lương tùy chỉnh từng người từng kỳ (nhập tự do hoặc từ mẫu)
@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class PayrollCustomItemService {

    PayrollCustomItemRepository payrollCustomItemRepository;
    EmployeeRepository employeeRepository;
    TemplateItemRepository templateItemRepository;
    PayrollService payrollService;

    @Transactional
    public PayrollCustomItemResponse create(PayrollCustomItemRequest request) {
        Employee employee = employeeRepository.findById(request.employeeId())
                .filter(e -> !Boolean.TRUE.equals(e.getIsDeleted()))
                .orElseThrow(() -> new AppException("EMPLOYEE_NOT_FOUND",
                        "Nhân viên không tồn tại", HttpStatus.NOT_FOUND));
        YearMonth month = parseMonth(request.period());
        payrollService.requirePeriodEditable(month.toString());
        TemplateItem templateItem = null;
        String code = request.code();
        String name = request.name();
        Boolean taxable = request.taxable();
        Boolean insurable = request.insurable();
        if (request.templateItemId() != null) {
            templateItem = templateItemRepository.findById(request.templateItemId())
                    .orElseThrow(() -> new AppException("TEMPLATE_ITEM_NOT_FOUND",
                            "Không tìm thấy khoản trong mẫu", HttpStatus.NOT_FOUND));
            if (code == null || code.isBlank()) {
                code = templateItem.getCode();
            }
            if (name == null || name.isBlank()) {
                name = templateItem.getName();
            }
            if (taxable == null) {
                taxable = templateItem.isTaxable();
            }
            if (insurable == null) {
                insurable = templateItem.isInsurable();
            }
        }
        if (code == null || code.isBlank() || name == null || name.isBlank()) {
            throw new AppException("CUSTOM_ITEM_INFO_REQUIRED",
                    "Khoản tự do phải nhập mã và tên khoản", HttpStatus.BAD_REQUEST);
        }
        code = code.trim().toUpperCase();
        if (payrollCustomItemRepository.findByEmployeeIdAndPeriodAndCode(
                employee.getId(), month.toString(), code).isPresent()) {
            throw new AppException("CUSTOM_ITEM_DUPLICATE",
                    "Nhân viên đã có khoản %s trong kỳ %s".formatted(code, month),
                    HttpStatus.CONFLICT);
        }
        PayrollCustomItem custom = new PayrollCustomItem();
        custom.setEmployee(employee);
        custom.setPeriod(month.toString());
        custom.setTemplateItem(templateItem);
        custom.setCode(code);
        custom.setName(name.trim());
        custom.setAmount(request.amount());
        custom.setTaxable(taxable == null ? true : taxable);
        custom.setInsurable(insurable != null && insurable);
        return toResponse(payrollCustomItemRepository.save(custom));
    }

    @Transactional(readOnly = true)
    public List<PayrollCustomItemResponse> listByPeriod(String period) {
        YearMonth month = parseMonth(period);
        return payrollCustomItemRepository.findByPeriodOrderById(month.toString())
                .stream().map(this::toResponse).toList();
    }

    @Transactional
    public void delete(Long id) {
        PayrollCustomItem custom = payrollCustomItemRepository.findById(id)
                .orElseThrow(() -> new AppException("CUSTOM_ITEM_NOT_FOUND",
                        "Không tìm thấy khoản tùy chỉnh", HttpStatus.NOT_FOUND));
        payrollService.requirePeriodEditable(custom.getPeriod());
        payrollCustomItemRepository.deleteById(id);
    }

    private PayrollCustomItemResponse toResponse(PayrollCustomItem custom) {
        return new PayrollCustomItemResponse(
                custom.getId(),
                custom.getEmployee().getId(),
                custom.getEmployee().getCode(),
                custom.getEmployee().getFullName(),
                custom.getPeriod(),
                custom.getTemplateItem() == null ? null : custom.getTemplateItem().getId(),
                custom.getCode(),
                custom.getName(),
                orZero(custom.getAmount()).setScale(0, RoundingMode.HALF_UP),
                custom.isTaxable(),
                custom.isInsurable());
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
