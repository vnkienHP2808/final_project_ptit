package com.smallbizmanager.backend.service;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.time.YearMonth;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

import org.apache.poi.ss.usermodel.Row;
import org.apache.poi.ss.usermodel.Sheet;
import org.apache.poi.ss.usermodel.Workbook;
import org.apache.poi.xssf.usermodel.XSSFWorkbook;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.request.PayrollUpdateRequest;
import com.smallbizmanager.backend.dto.response.PayrollDetailResponse;
import com.smallbizmanager.backend.dto.response.PayrollRowResponse;
import com.smallbizmanager.backend.dto.response.PayrollTableResponse;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.entity.LeaveRequest;
import com.smallbizmanager.backend.entity.Payroll;
import com.smallbizmanager.backend.entity.PayrollAdjustment;
import com.smallbizmanager.backend.entity.SalaryRule;
import com.smallbizmanager.backend.entity.User;
import com.smallbizmanager.backend.enums.ContractType;
import com.smallbizmanager.backend.enums.LeaveStatus;
import com.smallbizmanager.backend.enums.LeaveType;
import com.smallbizmanager.backend.enums.PayrollStatus;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.AttendanceRepository;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.LeaveRequestRepository;
import com.smallbizmanager.backend.repository.PayrollAdjustmentRepository;
import com.smallbizmanager.backend.repository.PayrollRepository;
import com.smallbizmanager.backend.repository.SalaryRuleRepository;
import com.smallbizmanager.backend.repository.UserRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import lombok.extern.slf4j.Slf4j;

@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
@Slf4j
public class PayrollService {

    static ZoneId ZONE = ZoneId.of("Asia/Ho_Chi_Minh");
    static List<PayrollStatus> FINAL_STATUSES = List.of(PayrollStatus.APPROVED, PayrollStatus.PAID);

    PayrollRepository payrollRepository;
    PayrollAdjustmentRepository payrollAdjustmentRepository;
    EmployeeRepository employeeRepository;
    AttendanceRepository attendanceRepository;
    LeaveRequestRepository leaveRequestRepository;
    SalaryRuleRepository salaryRuleRepository;
    UserRepository userRepository;

    // Toàn bộ tham số tính lương đọc từ salary_rules để luật đổi không phải sửa code
    record Rules(
        BigDecimal workdaysDivisor,
        BigDecimal otMultiplier,
        BigDecimal bhxhRate,
        BigDecimal bhytRate,
        BigDecimal bhtnRate,
        BigDecimal insuranceCap,
        BigDecimal bhtnCap,
        BigDecimal allowanceTotal,
        BigDecimal selfDeduction,
        BigDecimal dependentDeduction,
        List<PitBracket> pitBrackets
    ) {}

    record PitBracket(BigDecimal upperBound, BigDecimal rate) {}

    // Tính / tính lại bảng lương tháng (lưu DRAFT). Kỳ đã chốt thì không cho tính lại.
    @Transactional
    public PayrollTableResponse calculate(String monthParam) {
        YearMonth month = parseMonth(monthParam);
        requirePastMonth(month);
        String period = month.toString();
        if (payrollRepository.existsByPeriodAndStatusIn(period, FINAL_STATUSES)) {
            throw new AppException("PAYROLL_ALREADY_FINALIZED",
                    "Bảng lương kỳ này đã chốt, muốn sửa hãy tạo phiếu điều chỉnh", HttpStatus.CONFLICT);
        }

        Rules rules = loadRules(month.atEndOfMonth());
        LocalDate firstDay = month.atDay(1);
        LocalDate lastDay = month.atEndOfMonth();

        Map<Long, BigDecimal[]> attendance = attendanceMap(firstDay, lastDay);
        Map<Long, Long> unpaidDays = unpaidDaysMap(firstDay, lastDay);

        List<String> tableWarnings = new ArrayList<>();
        List<Payroll> saved = new ArrayList<>();
        for (Employee employee : activeEmployees(firstDay, lastDay)) {
            BigDecimal[] att = attendance.getOrDefault(employee.getId(),
                    new BigDecimal[]{BigDecimal.ZERO, BigDecimal.ZERO});
            long unpaid = unpaidDays.getOrDefault(employee.getId(), 0L);

            Payroll payroll = payrollRepository.findByEmployeeIdAndPeriod(employee.getId(), period)
                    .orElseGet(() -> {
                        Payroll created = new Payroll();
                        created.setEmployee(employee);
                        created.setPeriod(period);
                        created.setStatus(PayrollStatus.DRAFT);
                        created.setOtherDeduction(BigDecimal.ZERO);
                        return created;
                    });
            if (payroll.getStatus() != PayrollStatus.DRAFT) {
                throw new AppException("PAYROLL_ALREADY_FINALIZED",
                        "Bảng lương kỳ này đã chốt, muốn sửa hãy tạo phiếu điều chỉnh", HttpStatus.CONFLICT);
            }

            // Lương chính = lương cơ bản / ngày công chuẩn × công thực tế (bước 8)
            payroll.setBaseSalary(vnd(employee.getBaseSalary()));
            payroll.setAttendanceSalary(vnd(payroll.getBaseSalary()
                    .multiply(att[0])
                    .divide(rules.workdaysDivisor(), 10, RoundingMode.HALF_UP)));
            // Tăng ca = lương cơ bản / 26 / 8 × giờ tăng ca × hệ số (bước 9)
            payroll.setOtAmount(vnd(payroll.getBaseSalary()
                    .divide(rules.workdaysDivisor(), 10, RoundingMode.HALF_UP)
                    .divide(BigDecimal.valueOf(8), 10, RoundingMode.HALF_UP)
                    .multiply(att[1])
                    .multiply(rules.otMultiplier())));
            payroll.setAllowance(vnd(rules.allowanceTotal()));
            if (payroll.getOtherDeduction() == null) {
                payroll.setOtherDeduction(BigDecimal.ZERO);
            }

            List<String> warnings = new ArrayList<>();
            if (att[0].signum() == 0 && att[1].signum() == 0) {
                warnings.add("Chưa có dữ liệu chấm công tháng này, tạm tính 0 công");
            }
            settle(payroll, employee, rules, unpaid, warnings);

            saved.add(payrollRepository.save(payroll));
        }

        return toTable(month, saved, rules, false, tableWarnings);
    }

    // Xem bảng lương 1 kỳ
    @Transactional(readOnly = true)
    public PayrollTableResponse getTable(String monthParam) {
        YearMonth month = parseMonth(monthParam);
        List<Payroll> rows = payrollRepository.findByPeriodOrderById(month.toString());
        if (rows.isEmpty()) {
            throw new AppException("PAYROLL_NOT_FOUND",
                    "Chưa có bảng lương kỳ này, hãy tính lương trước", HttpStatus.NOT_FOUND);
        }
        Rules rules = loadRules(month.atEndOfMonth());
        boolean finalized = rows.stream().anyMatch(p -> FINAL_STATUSES.contains(p.getStatus()));
        return toTable(month, rows, rules, finalized, List.of());
    }

    // Chi tiết 1 dòng lương kèm lịch sử sửa tay
    @Transactional(readOnly = true)
    public PayrollDetailResponse getDetail(Long id) {
        Payroll payroll = payrollRepository.findWithEmployeeById(id)
                .orElseThrow(() -> new AppException("PAYROLL_NOT_FOUND",
                        "Không tìm thấy dòng lương", HttpStatus.NOT_FOUND));
        Rules rules = loadRules(YearMonth.parse(payroll.getPeriod()).atEndOfMonth());
        long unpaid = unpaidDaysOf(payroll.getEmployee().getId(),
                YearMonth.parse(payroll.getPeriod()).atDay(1),
                YearMonth.parse(payroll.getPeriod()).atEndOfMonth());
        List<String> warnings = new ArrayList<>();
        settleDryRun(payroll, payroll.getEmployee(), rules, unpaid, warnings);
        BigDecimal[] att = attendanceMap(
                YearMonth.parse(payroll.getPeriod()).atDay(1),
                YearMonth.parse(payroll.getPeriod()).atEndOfMonth())
                .getOrDefault(payroll.getEmployee().getId(),
                        new BigDecimal[]{BigDecimal.ZERO, BigDecimal.ZERO});
        return new PayrollDetailResponse(
                toRow(payroll, rules, warnings, att[0], att[1]),
                payrollAdjustmentRepository.findByPayrollIdOrderByCreatedAtDesc(id).stream()
                        .map(a -> new PayrollDetailResponse.AdjustmentResponse(
                                a.getId(), a.getFieldName(), a.getOldValue(), a.getNewValue(),
                                a.getReason(),
                                a.getCreatedBy() == null ? null : a.getCreatedBy().getUsername(),
                                a.getCreatedAt()))
                        .toList());
    }

    // Sửa thủ công dòng DRAFT (bước 17): trường nào null thì giữ nguyên,
    // reason bắt buộc, mỗi trường đổi ghi 1 dòng log (ngoại lệ 17.1)
    @Transactional
    public PayrollDetailResponse updateRow(Long id, PayrollUpdateRequest request, Long userId) {
        Payroll payroll = payrollRepository.findWithEmployeeById(id)
                .orElseThrow(() -> new AppException("PAYROLL_NOT_FOUND",
                        "Không tìm thấy dòng lương", HttpStatus.NOT_FOUND));
        if (payroll.getStatus() != PayrollStatus.DRAFT) {
            throw new AppException("PAYROLL_NOT_EDITABLE",
                    "Bảng lương đã chốt, muốn sửa hãy tạo phiếu điều chỉnh", HttpStatus.CONFLICT);
        }
        User editor = userRepository.getReferenceById(userId);

        logChange(payroll, "base_salary", payroll.getBaseSalary(), request.baseSalary(), request.reason(), editor,
                payroll::setBaseSalary);
        logChange(payroll, "attendance_salary", payroll.getAttendanceSalary(), request.attendanceSalary(),
                request.reason(), editor, payroll::setAttendanceSalary);
        logChange(payroll, "ot_amount", payroll.getOtAmount(), request.otAmount(),
                request.reason(), editor, payroll::setOtAmount);
        logChange(payroll, "allowance", payroll.getAllowance(), request.allowance(),
                request.reason(), editor, payroll::setAllowance);
        logChange(payroll, "other_deduction", payroll.getOtherDeduction(), request.otherDeduction(),
                request.reason(), editor, payroll::setOtherDeduction);

        YearMonth month = YearMonth.parse(payroll.getPeriod());
        Rules rules = loadRules(month.atEndOfMonth());
        long unpaid = unpaidDaysOf(payroll.getEmployee().getId(), month.atDay(1), month.atEndOfMonth());
        List<String> warnings = new ArrayList<>();
        settle(payroll, payroll.getEmployee(), rules, unpaid, warnings);
        payrollRepository.save(payroll);
        return getDetail(id);
    }

    // Chốt lương cả kỳ (bước 18): DRAFT -> APPROVED
    @Transactional
    public PayrollTableResponse finalizePeriod(String monthParam) {
        YearMonth month = parseMonth(monthParam);
        String period = month.toString();
        List<Payroll> rows = payrollRepository.findByPeriodOrderById(period);
        if (rows.isEmpty()) {
            throw new AppException("PAYROLL_NOT_FOUND",
                    "Chưa có bảng lương kỳ này, hãy tính lương trước", HttpStatus.NOT_FOUND);
        }
        if (rows.stream().anyMatch(p -> FINAL_STATUSES.contains(p.getStatus()))) {
            throw new AppException("PAYROLL_ALREADY_FINALIZED",
                    "Bảng lương kỳ này đã chốt, muốn sửa hãy tạo phiếu điều chỉnh", HttpStatus.CONFLICT);
        }
        for (Payroll payroll : rows) {
            payroll.setStatus(PayrollStatus.APPROVED);
        }
        payrollRepository.saveAll(rows);
        log.info("Đã chốt bảng lương kỳ {} ({} dòng)", period, rows.size());
        return getTable(monthParam);
    }

    // Xuất bảng lương Excel (bước 20)
    @Transactional(readOnly = true)
    public byte[] exportExcel(String monthParam) {
        PayrollTableResponse table = getTable(monthParam);
        try (Workbook workbook = new XSSFWorkbook();
                ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            Sheet sheet = workbook.createSheet("Bang luong " + table.month());
            String[] headers = {"STT", "Mã NV", "Họ tên", "Lương cơ bản", "Công", "Giờ OT",
                    "Lương chính", "Tăng ca", "Phụ cấp", "Tổng thu nhập", "Bảo hiểm",
                    "Thu nhập chịu thuế", "Thuế TNCN", "Thực nhận", "Trạng thái"};
            Row header = sheet.createRow(0);
            for (int i = 0; i < headers.length; i++) {
                header.createCell(i).setCellValue(headers[i]);
            }
            int rowIndex = 1;
            for (PayrollRowResponse row : table.rows()) {
                Row excelRow = sheet.createRow(rowIndex++);
                excelRow.createCell(0).setCellValue(rowIndex - 1);
                excelRow.createCell(1).setCellValue(orEmpty(row.employeeCode()));
                excelRow.createCell(2).setCellValue(orEmpty(row.fullName()));
                money(excelRow, 3, row.baseSalary());
                excelRow.createCell(4).setCellValue(row.workDays() == null ? 0 : row.workDays().doubleValue());
                excelRow.createCell(5).setCellValue(row.otHours() == null ? 0 : row.otHours().doubleValue());
                money(excelRow, 6, row.mainSalary());
                money(excelRow, 7, row.otAmount());
                money(excelRow, 8, row.allowance());
                money(excelRow, 9, row.grossIncome());
                money(excelRow, 10, row.insuranceDeduction());
                money(excelRow, 11, row.taxableIncome());
                money(excelRow, 12, row.pitAmount());
                money(excelRow, 13, row.netSalary());
                excelRow.createCell(14).setCellValue(row.status() == null ? "" : row.status().name());
            }
            Row total = sheet.createRow(rowIndex);
            total.createCell(2).setCellValue("Tổng thực nhận");
            money(total, 13, table.totalNet());
            for (int i = 0; i < headers.length; i++) {
                sheet.autoSizeColumn(i);
            }
            workbook.write(out);
            return out.toByteArray();
        } catch (IOException e) {
            throw new AppException("PAYROLL_EXPORT_FAILED",
                    "Xuất Excel thất bại, vui lòng thử lại", HttpStatus.INTERNAL_SERVER_ERROR);
        }
    }

    // ---- Tính toán ----

    // Chốt bảo hiểm + thuế + thực nhận từ các thành phần lương.
    // Dùng chung cho tính mới và tính lại sau khi sửa tay.
    void settle(Payroll payroll, Employee employee, Rules rules, long unpaidDays, List<String> warnings) {
        BigDecimal base = orZero(payroll.getBaseSalary());
        if (base.signum() == 0) {
            warnings.add("Lương cơ bản chưa được thiết lập");
        }
        BigDecimal gross = orZero(payroll.getAttendanceSalary())
                .add(orZero(payroll.getOtAmount()))
                .add(orZero(payroll.getAllowance()));

        BigDecimal insurance;
        if (employee.getInsuranceNo() == null || employee.getInsuranceNo().isBlank()) {
            insurance = BigDecimal.ZERO;
            warnings.add("Chưa có thông tin bảo hiểm nên không trừ bảo hiểm");
        } else if (unpaidDays > 14) {
            insurance = BigDecimal.ZERO;
            warnings.add("Nghỉ không lương quá 14 ngày nên tháng này không đóng bảo hiểm");
        } else {
            // BHXH + BHYT trần 20 lần lương cơ sở; BHTN trần riêng 20 lần lương tối thiểu vùng
            BigDecimal socialBase = base.min(rules.insuranceCap());
            BigDecimal social = socialBase.multiply(rules.bhxhRate().add(rules.bhytRate()))
                    .divide(BigDecimal.valueOf(100), 10, RoundingMode.HALF_UP);
            BigDecimal unemployment;
            if (ContractType.PROBATION.equals(employee.getContractType())) {
                unemployment = BigDecimal.ZERO;
                warnings.add("Hợp đồng thử việc nên không đóng bảo hiểm thất nghiệp");
            } else {
                BigDecimal bhtnBase = base.min(rules.bhtnCap());
                unemployment = bhtnBase.multiply(rules.bhtnRate())
                        .divide(BigDecimal.valueOf(100), 10, RoundingMode.HALF_UP);
            }
            insurance = social.add(unemployment);
        }

        int dependents = employee.getDependents() == null ? 0 : employee.getDependents();
        BigDecimal deduction = rules.selfDeduction()
                .add(rules.dependentDeduction().multiply(BigDecimal.valueOf(dependents)));
        BigDecimal taxable = gross.subtract(insurance).subtract(deduction);

        BigDecimal pit;
        if (employee.getPersonalTaxCode() == null || employee.getPersonalTaxCode().isBlank()) {
            pit = BigDecimal.ZERO;
            warnings.add("Chưa có mã số thuế cá nhân nên không tính được thuế thu nhập cá nhân");
        } else {
            pit = progressivePit(taxable.max(BigDecimal.ZERO), rules.pitBrackets());
        }

        payroll.setInsuranceDeduction(vnd(insurance));
        payroll.setNetSalary(vnd(gross.subtract(insurance).subtract(pit)
                .subtract(orZero(payroll.getOtherDeduction()))));
    }

    // Tính lại trên bản sao để lấy cảnh báo khi xem (không lưu DB)
    void settleDryRun(Payroll payroll, Employee employee, Rules rules, long unpaidDays, List<String> warnings) {
        Payroll copy = new Payroll();
        copy.setBaseSalary(payroll.getBaseSalary());
        copy.setAttendanceSalary(payroll.getAttendanceSalary());
        copy.setOtAmount(payroll.getOtAmount());
        copy.setAllowance(payroll.getAllowance());
        copy.setOtherDeduction(payroll.getOtherDeduction());
        settle(copy, employee, rules, unpaidDays, warnings);
    }

    // Thuế TNCN lũy tiến từng phần (bước 14)
    BigDecimal progressivePit(BigDecimal taxable, List<PitBracket> brackets) {
        BigDecimal tax = BigDecimal.ZERO;
        BigDecimal lower = BigDecimal.ZERO;
        for (PitBracket bracket : brackets) {
            if (taxable.compareTo(lower) <= 0) {
                break;
            }
            BigDecimal portion = taxable.min(bracket.upperBound()).subtract(lower);
            tax = tax.add(portion.multiply(bracket.rate())
                    .divide(BigDecimal.valueOf(100), 10, RoundingMode.HALF_UP));
            lower = bracket.upperBound();
        }
        return vnd(tax);
    }

    // ---- Đọc dữ liệu ----

    Rules loadRules(LocalDate at) {
        Map<String, List<SalaryRule>> byType = salaryRuleRepository.findAll().stream()
                .filter(r -> !r.getEffectiveFrom().isAfter(at)
                        && (r.getEffectiveTo() == null || !r.getEffectiveTo().isBefore(at)))
                .collect(Collectors.groupingBy(SalaryRule::getRuleType));
        BigDecimal workdays = ruleValue(byType, "CALC", "WORKDAYS");
        BigDecimal otMult = ruleValue(byType, "OT", "OT_MULTIPLIER");
        BigDecimal bhxh = ruleValue(byType, "INSURANCE", "BHXH");
        BigDecimal bhyt = ruleValue(byType, "INSURANCE", "BHYT");
        BigDecimal bhtn = ruleValue(byType, "INSURANCE", "BHTN");
        BigDecimal insCap = ruleValue(byType, "CALC", "INSURANCE_CAP");
        // DB cũ chưa seed BHTN_CAP thì dùng mặc định 20 lần lương tối thiểu vùng I 2026
        BigDecimal bhtnCap = ruleValueOrDefault(byType, "CALC", "BHTN_CAP", new BigDecimal("106200000"));
        BigDecimal self = ruleValue(byType, "DEDUCTION", "SELF");
        BigDecimal dependent = ruleValue(byType, "DEDUCTION", "DEPENDENT");
        BigDecimal allowance = byType.getOrDefault("ALLOWANCE", List.of()).stream()
                .map(SalaryRule::getRuleValue)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        List<PitBracket> brackets = byType.getOrDefault("PIT_BRACKET", List.of()).stream()
                .map(r -> new PitBracket(new BigDecimal(r.getRuleKey()), r.getRuleValue()))
                .sorted(Comparator.comparing(PitBracket::upperBound))
                .toList();
        if (brackets.isEmpty()) {
            throw new AppException("SALARY_RULE_MISSING",
                    "Thiếu biểu thuế TNCN, liên hệ quản trị viên", HttpStatus.INTERNAL_SERVER_ERROR);
        }
        return new Rules(workdays, otMult, bhxh, bhyt, bhtn, insCap, bhtnCap, allowance, self, dependent, brackets);
    }

    BigDecimal ruleValueOrDefault(Map<String, List<SalaryRule>> byType, String type, String key, BigDecimal fallback) {
        return byType.getOrDefault(type, List.of()).stream()
                .filter(r -> r.getRuleKey().equals(key))
                .max(Comparator.comparing(SalaryRule::getEffectiveFrom))
                .map(SalaryRule::getRuleValue)
                .orElse(fallback);
    }

    BigDecimal ruleValue(Map<String, List<SalaryRule>> byType, String type, String key) {
        return byType.getOrDefault(type, List.of()).stream()
                .filter(r -> r.getRuleKey().equals(key))
                .max(Comparator.comparing(SalaryRule::getEffectiveFrom))
                .map(SalaryRule::getRuleValue)
                .orElseThrow(() -> new AppException("SALARY_RULE_MISSING",
                        "Thiếu quy tắc lương " + type + "." + key + ", liên hệ quản trị viên",
                        HttpStatus.INTERNAL_SERVER_ERROR));
    }

    List<Employee> activeEmployees(LocalDate firstDay, LocalDate lastDay) {
        return employeeRepository.findByIsDeletedFalse().stream()
                .filter(e -> e.getStartDate() != null
                        && !e.getStartDate().isAfter(lastDay)
                        && (e.getEndDate() == null || !e.getEndDate().isBefore(firstDay)))
                .toList();
    }

    Map<Long, BigDecimal[]> attendanceMap(LocalDate firstDay, LocalDate lastDay) {
        Map<Long, BigDecimal[]> map = new HashMap<>();
        for (AttendanceRepository.MonthlyAttendanceRow row
                : attendanceRepository.sumMonthly(firstDay, lastDay)) {
            map.put(row.getEmployeeId(),
                    new BigDecimal[]{orZero(row.getWorkDays()), orZero(row.getOtHours())});
        }
        return map;
    }

    Map<Long, Long> unpaidDaysMap(LocalDate firstDay, LocalDate lastDay) {
        Map<Long, Long> map = new HashMap<>();
        for (LeaveRequest leave : leaveRequestRepository.findApprovedOverlapping(
                LeaveStatus.APPROVED, LeaveType.UNPAID, firstDay, lastDay)) {
            if (leave.getEmployee() == null) {
                continue;
            }
            long days = overlapDays(leave.getStartDate(), leave.getEndDate(), firstDay, lastDay);
            map.merge(leave.getEmployee().getId(), days, Long::sum);
        }
        return map;
    }

    long unpaidDaysOf(Long employeeId, LocalDate firstDay, LocalDate lastDay) {
        return unpaidDaysMap(firstDay, lastDay).getOrDefault(employeeId, 0L);
    }

    long overlapDays(LocalDate start, LocalDate end, LocalDate firstDay, LocalDate lastDay) {
        LocalDate from = start.isAfter(firstDay) ? start : firstDay;
        LocalDate to = end.isBefore(lastDay) ? end : lastDay;
        return from.isAfter(to) ? 0 : ChronoUnit.DAYS.between(from, to) + 1;
    }

    // ---- Trình bày ----

    PayrollTableResponse toTable(YearMonth month, List<Payroll> rows, Rules rules,
            boolean finalized, List<String> warnings) {
        List<PayrollRowResponse> items = new ArrayList<>();
        BigDecimal totalNet = BigDecimal.ZERO;
        Map<Long, BigDecimal[]> attendance = attendanceMap(month.atDay(1), month.atEndOfMonth());
        // tính 1 lần cho cả bảng, tránh query đơn nghỉ lặp lại theo từng NV
        Map<Long, Long> unpaidMap = finalized
                ? Map.of()
                : unpaidDaysMap(month.atDay(1), month.atEndOfMonth());
        for (Payroll payroll : rows) {
            List<String> rowWarnings = new ArrayList<>();
            BigDecimal[] att = new BigDecimal[]{BigDecimal.ZERO, BigDecimal.ZERO};
            if (payroll.getEmployee() != null) {
                att = attendance.getOrDefault(payroll.getEmployee().getId(), att);
            }
            if (!finalized && payroll.getEmployee() != null) {
                long unpaid = unpaidMap.getOrDefault(payroll.getEmployee().getId(), 0L);
                settleDryRun(payroll, payroll.getEmployee(), rules, unpaid, rowWarnings);
            }
            items.add(toRow(payroll, rules, rowWarnings, att[0], att[1]));
            totalNet = totalNet.add(orZero(payroll.getNetSalary()));
        }
        List<String> allWarnings = new ArrayList<>(warnings);
        if (!finalized) {
            for (PayrollRowResponse item : items) {
                for (String warning : item.warnings()) {
                    allWarnings.add(item.employeeCode() + " (" + item.fullName() + "): " + warning);
                }
            }
        }
        return new PayrollTableResponse(month, finalized, items.size(), vnd(totalNet), allWarnings, items);
    }

    PayrollRowResponse toRow(Payroll payroll, Rules rules, List<String> warnings,
            BigDecimal workDays, BigDecimal otHours) {
        Employee employee = payroll.getEmployee();
        int dependents = employee == null || employee.getDependents() == null
                ? 0 : employee.getDependents();
        BigDecimal gross = orZero(payroll.getAttendanceSalary())
                .add(orZero(payroll.getOtAmount()))
                .add(orZero(payroll.getAllowance()));
        BigDecimal taxable = gross.subtract(orZero(payroll.getInsuranceDeduction()))
                .subtract(rules.selfDeduction())
                .subtract(rules.dependentDeduction().multiply(BigDecimal.valueOf(dependents)));
        BigDecimal pit = gross.subtract(orZero(payroll.getInsuranceDeduction()))
                .subtract(orZero(payroll.getOtherDeduction()))
                .subtract(orZero(payroll.getNetSalary()));
        return new PayrollRowResponse(
                payroll.getId(),
                employee == null ? null : employee.getId(),
                employee == null ? null : employee.getCode(),
                employee == null ? null : employee.getFullName(),
                orZero(payroll.getBaseSalary()),
                vnd(workDays),
                vnd(otHours),
                orZero(payroll.getAttendanceSalary()),
                orZero(payroll.getOtAmount()),
                orZero(payroll.getAllowance()),
                vnd(gross),
                orZero(payroll.getInsuranceDeduction()),
                vnd(taxable),
                vnd(pit.max(BigDecimal.ZERO)),
                orZero(payroll.getNetSalary()),
                payroll.getStatus(),
                List.copyOf(warnings));
    }

    // ---- Hỗ trợ ----

    YearMonth parseMonth(String monthParam) {
        if (monthParam == null || monthParam.isBlank()) {
            throw new AppException("MONTH_REQUIRED", "Vui lòng chọn kỳ lương", HttpStatus.BAD_REQUEST);
        }
        try {
            return YearMonth.parse(monthParam.trim());
        } catch (DateTimeParseException e) {
            throw new AppException("INVALID_MONTH",
                    "Kỳ lương phải có định dạng yyyy-MM (ví dụ 2026-09)", HttpStatus.BAD_REQUEST);
        }
    }

    // Chỉ được tính tháng đã qua — tháng hiện tại chấm công chưa xong (ngoại lệ 5.1)
    void requirePastMonth(YearMonth month) {
        if (!month.isBefore(YearMonth.now(ZONE))) {
            throw new AppException("ATTENDANCE_NOT_FINALIZED",
                    "Vui lòng chốt bảng chấm công trước khi tính lương", HttpStatus.BAD_REQUEST);
        }
    }

    void logChange(Payroll payroll, String field, BigDecimal oldValue, BigDecimal newValue,
            String reason, User editor, java.util.function.Consumer<BigDecimal> setter) {
        if (newValue == null) {
            return;
        }
        BigDecimal before = orZero(oldValue);
        if (before.compareTo(newValue) == 0) {
            return;
        }
        setter.accept(newValue);
        PayrollAdjustment adjustment = new PayrollAdjustment();
        adjustment.setPayroll(payroll);
        adjustment.setFieldName(field);
        adjustment.setOldValue(before);
        adjustment.setNewValue(newValue);
        adjustment.setReason(reason);
        adjustment.setCreatedBy(editor);
        payrollAdjustmentRepository.save(adjustment);
    }

    void money(Row row, int column, BigDecimal value) {
        row.createCell(column).setCellValue(value == null ? 0 : value.doubleValue());
    }

    String orEmpty(String value) {
        return value == null ? "" : value;
    }

    BigDecimal orZero(BigDecimal value) {
        return value == null ? BigDecimal.ZERO : value;
    }

    BigDecimal vnd(BigDecimal value) {
        return orZero(value).setScale(0, RoundingMode.HALF_UP);
    }
}
