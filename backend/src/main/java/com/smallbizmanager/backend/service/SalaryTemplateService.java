package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.time.YearMonth;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.List;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.request.PayrollCustomItemRequest;
import com.smallbizmanager.backend.dto.request.SalaryTemplateRequest;
import com.smallbizmanager.backend.dto.request.TemplateItemRequest;
import com.smallbizmanager.backend.dto.response.PayrollCustomItemResponse;
import com.smallbizmanager.backend.dto.response.SalaryTemplateResponse;
import com.smallbizmanager.backend.dto.response.TemplateItemResponse;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.entity.PayrollCustomItem;
import com.smallbizmanager.backend.entity.SalaryTemplate;
import com.smallbizmanager.backend.entity.TemplateItem;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.PayrollCustomItemRepository;
import com.smallbizmanager.backend.repository.SalaryTemplateRepository;
import com.smallbizmanager.backend.repository.TemplateItemRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// Mẫu bảng lương: bộ khoản tùy chỉnh dùng chung + áp vào kỳ sinh hàng loạt
// khoản từng người; khoản lẻ nhập tự do không cần mẫu
@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class SalaryTemplateService {

    SalaryTemplateRepository salaryTemplateRepository;
    TemplateItemRepository templateItemRepository;
    PayrollCustomItemRepository payrollCustomItemRepository;
    EmployeeRepository employeeRepository;
    PayrollService payrollService;

    @Transactional
    public SalaryTemplateResponse createTemplate(SalaryTemplateRequest request) {
        if (salaryTemplateRepository.findByName(request.name().trim()).isPresent()) {
            throw new AppException("TEMPLATE_DUPLICATE",
                    "Tên mẫu đã tồn tại", HttpStatus.CONFLICT);
        }
        SalaryTemplate template = new SalaryTemplate();
        template.setName(request.name().trim());
        template.setDepartment(blankToNull(request.department()));
        template.setActive(request.active() == null ? true : request.active());
        template.setNote(request.note());
        SalaryTemplate saved = salaryTemplateRepository.save(template);
        return toTemplateResponse(saved, 0);
    }

    @Transactional
    public SalaryTemplateResponse updateTemplate(Long id, SalaryTemplateRequest request) {
        SalaryTemplate template = salaryTemplateRepository.findById(id)
                .orElseThrow(() -> new AppException("TEMPLATE_NOT_FOUND",
                        "Không tìm thấy mẫu bảng lương", HttpStatus.NOT_FOUND));
        salaryTemplateRepository.findByName(request.name().trim())
                .filter(t -> !t.getId().equals(id))
                .ifPresent(t -> {
                    throw new AppException("TEMPLATE_DUPLICATE",
                            "Tên mẫu đã tồn tại", HttpStatus.CONFLICT);
                });
        template.setName(request.name().trim());
        template.setDepartment(blankToNull(request.department()));
        if (request.active() != null) {
            template.setActive(request.active());
        }
        template.setNote(request.note());
        SalaryTemplate saved = salaryTemplateRepository.save(template);
        return toTemplateResponse(saved, templateItemRepository
                .findByTemplateIdOrderByCodeAsc(id).size());
    }

    @Transactional(readOnly = true)
    public List<SalaryTemplateResponse> listTemplates() {
        return salaryTemplateRepository.findAllByOrderByNameAsc().stream()
                .map(t -> toTemplateResponse(t, templateItemRepository
                        .findByTemplateIdOrderByCodeAsc(t.getId()).size()))
                .toList();
    }

    @Transactional
    public void deleteTemplate(Long id) {
        SalaryTemplate template = salaryTemplateRepository.findById(id)
                .orElseThrow(() -> new AppException("TEMPLATE_NOT_FOUND",
                        "Không tìm thấy mẫu bảng lương", HttpStatus.NOT_FOUND));
        List<TemplateItem> items = templateItemRepository.findByTemplateIdOrderByCodeAsc(id);
        for (TemplateItem item : items) {
            requireItemUnused(item.getId());
        }
        for (TemplateItem item : items) {
            templateItemRepository.deleteById(item.getId());
        }
        salaryTemplateRepository.deleteById(template.getId());
    }

    @Transactional
    public TemplateItemResponse createItem(TemplateItemRequest request) {
        SalaryTemplate template = salaryTemplateRepository.findById(request.templateId())
                .orElseThrow(() -> new AppException("TEMPLATE_NOT_FOUND",
                        "Không tìm thấy mẫu bảng lương", HttpStatus.NOT_FOUND));
        String code = request.code().trim().toUpperCase();
        if (templateItemRepository.findByTemplateIdAndCode(template.getId(), code).isPresent()) {
            throw new AppException("TEMPLATE_ITEM_DUPLICATE",
                    "Mã khoản đã có trong mẫu", HttpStatus.CONFLICT);
        }
        TemplateItem item = new TemplateItem();
        item.setTemplate(template);
        item.setCode(code);
        item.setName(request.name().trim());
        item.setDefaultAmount(request.defaultAmount());
        item.setTaxable(request.taxable() == null ? true : request.taxable());
        item.setInsurable(request.insurable() != null && request.insurable());
        return toItemResponse(templateItemRepository.save(item));
    }

    @Transactional(readOnly = true)
    public List<TemplateItemResponse> listItems(Long templateId) {
        return templateItemRepository.findByTemplateIdOrderByCodeAsc(templateId)
                .stream().map(this::toItemResponse).toList();
    }

    @Transactional
    public void deleteItem(Long id) {
        if (!templateItemRepository.existsById(id)) {
            throw new AppException("TEMPLATE_ITEM_NOT_FOUND",
                    "Không tìm thấy khoản trong mẫu", HttpStatus.NOT_FOUND);
        }
        requireItemUnused(id);
        templateItemRepository.deleteById(id);
    }

    // Khoản mẫu đang sinh dữ liệu kỳ lương thì không xóa (tránh lỗi khóa ngoại
    // và mất vết đối chiếu): ngừng dùng bằng cách tắt mẫu (active=false)
    private void requireItemUnused(Long itemId) {
        if (payrollCustomItemRepository.existsByTemplateItemId(itemId)) {
            throw new AppException("TEMPLATE_ITEM_IN_USE",
                    "Khoản trong mẫu đang dùng ở kỳ lương, ngừng mẫu thay vì xóa",
                    HttpStatus.CONFLICT);
        }
    }

    // Áp mẫu vào kỳ: sinh khoản từng người trong phạm vi (phòng của mẫu hoặc
    // toàn công ty); khoản cùng mã đã có thì bỏ qua
    @Transactional
    public List<PayrollCustomItemResponse> applyTemplate(Long templateId, String periodParam) {
        SalaryTemplate template = salaryTemplateRepository.findById(templateId)
                .orElseThrow(() -> new AppException("TEMPLATE_NOT_FOUND",
                        "Không tìm thấy mẫu bảng lương", HttpStatus.NOT_FOUND));
        if (!template.isActive()) {
            throw new AppException("TEMPLATE_INACTIVE",
                    "Mẫu đã ngừng dùng", HttpStatus.BAD_REQUEST);
        }
        YearMonth month = parseMonth(periodParam);
        payrollService.requirePeriodEditable(month.toString());
        List<TemplateItem> items = templateItemRepository
                .findByTemplateIdOrderByCodeAsc(templateId);
        if (items.isEmpty()) {
            throw new AppException("TEMPLATE_EMPTY",
                    "Mẫu chưa có khoản nào", HttpStatus.BAD_REQUEST);
        }
        List<PayrollCustomItemResponse> created = new ArrayList<>();
        LocalDate firstDay = month.atDay(1);
        LocalDate lastDay = month.atEndOfMonth();
        for (Employee employee : employeeRepository.findAll()) {
            if (Boolean.TRUE.equals(employee.getIsDeleted())) {
                continue;
            }
            // Chỉ sinh khoản cho người có làm việc trong kỳ (tránh dòng mồ côi cho
            // người vào sau/nghỉ trước kỳ — khoản mồ côi không vào lương nhưng gây rác)
            if (employee.getStartDate() != null && employee.getStartDate().isAfter(lastDay)) {
                continue;
            }
            if (employee.getEndDate() != null && employee.getEndDate().isBefore(firstDay)) {
                continue;
            }
            if (template.getDepartment() != null
                    && !template.getDepartment().equalsIgnoreCase(
                            employee.getDepartment() == null ? "" : employee.getDepartment())) {
                continue;
            }
            for (TemplateItem item : items) {
                if (payrollCustomItemRepository.findByEmployeeIdAndPeriodAndCode(
                        employee.getId(), month.toString(), item.getCode()).isPresent()) {
                    continue;
                }
                if (item.getDefaultAmount() == null || item.getDefaultAmount().signum() <= 0) {
                    // Khoản mẫu tiền 0 vi phạm CHECK (amount > 0) của kỳ lương — bỏ qua,
                    // muốn dùng thì nhập tay qua /api/payroll-custom-items
                    continue;
                }
                PayrollCustomItem custom = new PayrollCustomItem();
                custom.setEmployee(employee);
                custom.setPeriod(month.toString());
                custom.setTemplateItem(item);
                custom.setCode(item.getCode());
                custom.setName(item.getName());
                custom.setAmount(item.getDefaultAmount());
                custom.setTaxable(item.isTaxable());
                custom.setInsurable(item.isInsurable());
                created.add(toCustomResponse(payrollCustomItemRepository.save(custom)));
            }
        }
        return created;
    }

    private SalaryTemplateResponse toTemplateResponse(SalaryTemplate template, int itemCount) {
        return new SalaryTemplateResponse(
                template.getId(), template.getName(), template.getDepartment(),
                template.isActive(), template.getNote(), itemCount);
    }

    private TemplateItemResponse toItemResponse(TemplateItem item) {
        return new TemplateItemResponse(
                item.getId(), item.getTemplate().getId(), item.getCode(), item.getName(),
                orZero(item.getDefaultAmount()).setScale(0, RoundingMode.HALF_UP),
                item.isTaxable(), item.isInsurable());
    }

    private PayrollCustomItemResponse toCustomResponse(PayrollCustomItem custom) {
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

    private String blankToNull(String value) {
        return value == null || value.isBlank() ? null : value.trim();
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
