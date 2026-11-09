package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.DayOfWeek;
import java.time.Instant;
import java.time.LocalDate;
import java.time.YearMonth;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.Function;
import java.util.stream.Collectors;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.config.PayrollProperties;
import com.smallbizmanager.backend.dto.request.PayrollUpdateRequest;
import com.smallbizmanager.backend.dto.response.AttendanceHolidayResponse;
import com.smallbizmanager.backend.dto.response.PayrollRowResponse;
import com.smallbizmanager.backend.dto.response.PayrollTableResponse;
import com.smallbizmanager.backend.entity.Attendance;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.entity.Payroll;
import com.smallbizmanager.backend.enums.AttendanceStatus;
import com.smallbizmanager.backend.enums.ContractType;
import com.smallbizmanager.backend.enums.PayrollStatus;
import com.smallbizmanager.backend.enums.SalaryRuleKey;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.AttendanceRepository;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.PayrollRepository;

import lombok.AccessLevel;
import lombok.experimental.FieldDefaults;

// UC19 — Bảng lương THÁNG (8 bước theo tài liệu nghiệp vụ). Toàn bộ tính lương + bảng +
// duyệt/chi nằm trong MỘT file (chủ ý gọn); dữ liệu giữ đúng 1 entity Payroll (bảng
// payrolls). Luồng: DRAFT -> APPROVED -> PAID, chốt rồi không sửa.
// Tiền làm thêm: UC19 trả làm thêm BAN NGÀY — ngày thường x150%, ngày nghỉ hằng tuần
// x200%, ngày lễ/tết x300% (Đ.98 BLLĐ 2019; Đ.55 NĐ 145/2020). Làm việc/làm thêm BAN ĐÊM
// (22h-6h, Đ.106 BLLĐ 2019) chưa thuộc phạm vi UC19, phải chi trả/xử lý riêng.
//
// Căn cứ pháp lý đang hiệu lực (mốc 2026) cho từng nhóm nghiệp vụ:
// - BLLĐ 45/2019/QH14: Đ.90 (mức lương không thấp hơn LTTV), Đ.94-97 (trả lương, kỳ hạn),
//   Đ.98 (tiền lương làm thêm giờ, làm việc ban đêm), Đ.102 (khấu trừ không quá 30%),
//   Đ.106 (giờ làm việc ban đêm 22h-6h), Đ.111-112 (nghỉ hằng tuần, lễ tết hưởng lương),
//   Đ.113 (phép năm hưởng nguyên lương), Đ.115 (nghỉ không hưởng lương).
// - NĐ 145/2020/NĐ-CP: hướng dẫn BLLĐ (Đ.55 tiền lương làm thêm giờ, Đ.56 làm việc ban
//   đêm, cách quy đổi tiền lương ngày/giờ).
// - NĐ 293/2025/NĐ-CP (hiệu lực 01/01/2026): LTTV tháng — mức từng vùng cấu hình
//   tại application.yaml -> payroll.minimum-wages.
// - BHXH/BHYT (Luật BHXH, Luật BHYT) + BHTN (Luật Việc làm): NLĐ đóng 10,5%
//   (8% + 1,5% + 1%); sàn đóng 2,53tr (mức tham chiếu từ 01/7/2026), trần BHXH/BHYT
//   = 20 lần mức tham chiếu = 50,6tr, trần BHTN = 20 lần LTTV tháng của vùng.
// - Thuế TNCN: Luật 109/2025/QH15 (hiệu lực 01/7/2026, áp dụng từ kỳ tính thuế 2026):
//   Đ.9 biểu lũy tiến 5 bậc 5/10/20/30/35%; Đ.10 giảm trừ gia cảnh 15,5tr + 6,2tr/người
//   phụ thuộc (NQ 110/2025/UBTVQH15); NĐ 253/2026/NĐ-CP: khấu trừ 10% với thu nhập từ
//   5tr/lần (không HĐLĐ dưới 3 tháng/thử việc), Đ.26 miễn thuế TOÀN BỘ tiền làm thêm
//   giờ/làm việc ban đêm trả đúng mức luật (Đ.26.3: chỉ phần vượt mức luật mới chịu thuế).
@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
public class PayrollService {

    PayrollRepository payrollRepository;
    EmployeeRepository employeeRepository;
    AttendanceRepository attendanceRepository;
    // lịch tháng: ngày công chuẩn, ngày nghỉ hằng tuần (Đ.111), ngày lễ (Đ.112)
    AttendanceCalendarService attendanceCalendarService;
    // tham số mặc định nằm trong application.yaml -> payroll.*
    PayrollProperties payrollProperties;
    // quy tắc lương trong DB (nếu có) được ưu tiên hơn mặc định ở trên
    SalaryRuleService salaryRuleService;
    // biểu thuế TNCN lũy tiến có hiệu lực theo thời gian
    TaxPolicyService taxPolicyService;

    public PayrollService(PayrollRepository payrollRepository,
            EmployeeRepository employeeRepository,
            AttendanceRepository attendanceRepository,
            AttendanceCalendarService attendanceCalendarService,
            PayrollProperties payrollProperties,
            SalaryRuleService salaryRuleService,
            TaxPolicyService taxPolicyService) {
        this.payrollRepository = payrollRepository;
        this.employeeRepository = employeeRepository;
        this.attendanceRepository = attendanceRepository;
        this.attendanceCalendarService = attendanceCalendarService;
        this.payrollProperties = payrollProperties;
        this.salaryRuleService = salaryRuleService;
        this.taxPolicyService = taxPolicyService;
    }

    // ==================== API cho controller ====================

    // Tính (hoặc tính lại) bảng lương tháng: tạo/ghi đè các dòng DRAFT, giữ nguyên
    // phụ cấp/thưởng/khấu trừ đã nhập tay. Kỳ đã có dòng APPROVED/PAID thì chặn (chốt sổ).
    // Chỉ cho tính tháng hiện tại hoặc đã qua, không tính trước.
    @Transactional
    public PayrollTableResponse calculate(String monthParam) {
        YearMonth ym = parseMonth(monthParam);
        if (ym.isAfter(YearMonth.now())) {
            throw new AppException("FUTURE_PERIOD",
                    "Chỉ tính lương tháng đã qua, không tính trước", HttpStatus.BAD_REQUEST);
        }
        requireDraft(ym.toString());
        AttendanceCalendarService.MonthCalendar calendar = attendanceCalendarService.monthCalendar(ym);
        int standardDays = calendar.standardDays();
        Set<DayOfWeek> weeklyRest = calendar.weeklyRestDays();
        Set<LocalDate> holidays = calendar.holidays().stream()
                .map(AttendanceHolidayResponse::date)
                .collect(Collectors.toSet());
        Map<String, Attendance> records = attendanceMap(ym);
        // nạp 1 lần cho cả bảng lương; key không có trong DB sẽ fallback về payroll.*
        SalaryRuleSnapshot rules = salaryRuleService.snapshot(ym.atEndOfMonth());
        // biểu thuế TNCN áp theo ngày cuối kỳ; không có policy thì fallback YAML
        TaxPolicySnapshot taxPolicy = taxPolicyService.snapshot(ym.atEndOfMonth()).orElse(null);
        for (Employee emp : employeeRepository.findByIsDeletedFalseOrderByCodeAsc()) {
            Payroll row = payrollRepository.findByEmployeeIdAndPeriod(emp.getId(), ym.toString())
                    .orElseGet(() -> {
                        Payroll fresh = new Payroll();
                        fresh.setEmployee(emp);
                        fresh.setPeriod(ym.toString());
                        fresh.setStatus(PayrollStatus.DRAFT);
                        return fresh;
                    });
            if (row.getStatus() != PayrollStatus.DRAFT) {
                continue;
            }
            applyAttendance(emp, row, ym, standardDays, records, weeklyRest, holidays, rules, taxPolicy);
            payrollRepository.save(row);
        }
        return buildTable(ym, standardDays);
    }

    // Sửa tay phụ cấp/thưởng/khấu trừ trên bảng nháp (chỉ dòng DRAFT).
    // Khấu trừ khác được kiểm lại khi tính tổng theo cấu hình payroll.tax.max-other-deduction-rate.
    @Transactional
    public PayrollRowResponse updateRow(Long id, PayrollUpdateRequest request) {
        Payroll row = payrollRepository.findById(id)
                .orElseThrow(() -> new AppException("PAYROLL_NOT_FOUND",
                        "Không tìm thấy dòng lương", HttpStatus.NOT_FOUND));
        if (row.getStatus() != PayrollStatus.DRAFT) {
            throw new AppException("PAYROLL_LOCKED",
                    "Bảng lương đã chốt, không được sửa", HttpStatus.CONFLICT);
        }
        if (request.allowance() != null) {
            row.setAllowance(request.allowance());
        }
        if (request.bonus() != null) {
            row.setBonus(request.bonus());
        }
        if (request.otherDeduction() != null) {
            row.setOtherDeduction(request.otherDeduction());
        }
        LocalDate periodEnd = periodEnd(row.getPeriod());
        SalaryRuleSnapshot rules = salaryRuleService.snapshot(periodEnd);
        recalcTotals(row, rules, taxPolicyService.snapshot(periodEnd).orElse(null));
        return toRow(payrollRepository.save(row), rules);
    }

    // Duyệt bảng lương tháng: toàn bộ dòng DRAFT -> APPROVED. Duyệt xong chặn sửa và
    // chặn tính lại; cũng là mốc khóa sổ chấm công tháng (PayrollLockChecker dùng chung).
    @Transactional
    public PayrollTableResponse approve(String monthParam) {
        YearMonth ym = parseMonth(monthParam);
        approveRows(ym);
        return buildTable(ym, standardDaysOf(ym));
    }

    // Xác nhận đã chi lương: APPROVED -> PAID + đóng dấu thời điểm chi trả.
    // (Đ.94-97 BLLĐ 2019: trả lương đầy đủ, đúng kỳ hạn — mốc PAID là xác nhận nghĩa vụ.)
    @Transactional
    public PayrollTableResponse markPaid(String monthParam) {
        YearMonth ym = parseMonth(monthParam);
        markPaidRows(ym);
        return buildTable(ym, standardDaysOf(ym));
    }

    // Đọc bảng lương tháng: gom dòng theo kỳ, tổng thực nhận, cờ chốt sổ và ghi chú nghiệp vụ.
    @Transactional(readOnly = true)
    public PayrollTableResponse getTable(String monthParam) {
        YearMonth ym = parseMonth(monthParam);
        return buildTable(ym, standardDaysOf(ym));
    }

    // ==================== Tính lương (8 bước tài liệu) ====================

    // Bước 1-3: chốt công thực tế + giờ làm thêm rồi quy ra lương theo công và tiền làm thêm.
    // - Ngày có mặt: cộng workAmount (chấm công để sẵn 1 công).
    // - Ngày lễ: chấm công đã tạo sẵn 1 công hưởng nguyên lương (Đ.112 BLLĐ 2019,
    //   đồng bộ từ AttendanceCalendarService.syncHolidayRecords).
    // - Nghỉ phép hằng năm: chấm công để 0 công nhưng lương vẫn nguyên ngày
    //   (Đ.113 BLLĐ 2019) — dòng LEAVE chỉ sinh cho phép năm; nghỉ không lương/ốm
    //   đau/thai sản là ABSENT nên không được tính công.
    // - Lương công = lương tháng x công thực tế / ngày công chuẩn của tháng
    //   (mẫu số nhập ở màn chấm công; cách quy lương ngày theo NĐ 145/2020/NĐ-CP).
    // - Tiền làm thêm (ban ngày) = lương giờ x giờ OT x hệ số ngày; công nhập vào ngày
    //   nghỉ hằng tuần quy đổi 8 giờ/công (đồng bộ cách hiển thị của màn chấm công).
    void applyAttendance(Employee emp, Payroll row, YearMonth ym, int standardDays,
            Map<String, Attendance> records, Set<DayOfWeek> weeklyRest, Set<LocalDate> holidays,
            SalaryRuleSnapshot rules, TaxPolicySnapshot taxPolicy) {
        BigDecimal hoursPerWorkDay = rules.value(SalaryRuleKey.WORK_HOURS_PER_DAY,
                payrollProperties.getWork().getHoursPerDay());
        // lương giờ = lương tháng / (ngày công chuẩn x số giờ/ngày) — quy đổi theo Đ.55 NĐ 145/2020
        BigDecimal hourly = emp.getBaseSalary()
                .divide(BigDecimal.valueOf(standardDays).multiply(hoursPerWorkDay), 4, RoundingMode.HALF_UP);
        BigDecimal actual = BigDecimal.ZERO;
        BigDecimal otHours = BigDecimal.ZERO;
        BigDecimal otAmount = BigDecimal.ZERO;
        for (int d = 1; d <= ym.lengthOfMonth(); d++) {
            LocalDate date = ym.atDay(d);
            Attendance a = records.get(emp.getId() + "|" + date);
            if (a == null || a.getStatus() == AttendanceStatus.ABSENT) {
                continue;
            }
            BigDecimal work = orZero(a.getWorkAmount());
            BigDecimal ot = orZero(a.getOtHours());
            if (!holidays.contains(date) && weeklyRest.contains(date.getDayOfWeek())) {
                // Ngày nghỉ hằng tuần: mọi công/giờ làm trong ngày là làm thêm (Đ.98.1.b
                // BLLĐ 2019), 1 công nhập tay = số giờ/ngày cấu hình (đồng bộ màn chấm công)
                BigDecimal hours = work.multiply(hoursPerWorkDay).add(ot);
                otHours = otHours.add(hours);
                otAmount = otAmount.add(otAmountOf(hours, hourly,
                        rules.value(SalaryRuleKey.OVERTIME_WEEKLY_REST_RATE,
                                payrollProperties.getOvertime().getWeeklyRestRate())));
                continue;
            }
            // ngày lễ giữ 1 công hưởng nguyên lương (Đ.112); phép năm nguyên ngày (Đ.113)
            actual = actual.add(a.getStatus() == AttendanceStatus.LEAVE ? BigDecimal.ONE : work);
            if (ot.signum() > 0) {
                // làm thêm ngày lễ, ngày nghỉ có hưởng lương: >= 300% (Đ.98.1.c BLLĐ 2019)
                boolean paidDayOff = holidays.contains(date) || a.getStatus() == AttendanceStatus.LEAVE;
                otHours = otHours.add(ot);
                otAmount = otAmount.add(otAmountOf(ot, hourly,
                        paidDayOff
                                ? rules.value(SalaryRuleKey.OVERTIME_HOLIDAY_RATE,
                                        payrollProperties.getOvertime().getHolidayRate())
                                : rules.value(SalaryRuleKey.OVERTIME_NORMAL_RATE,
                                        payrollProperties.getOvertime().getNormalRate())));
            }
        }
        row.setBaseSalary(emp.getBaseSalary());
        row.setStandardDays(standardDays);
        row.setWorkDays(actual);
        row.setOtHours(otHours);
        row.setOtAmount(otAmount);
        row.setAttendanceSalary(emp.getBaseSalary()
                .multiply(actual)
                .divide(BigDecimal.valueOf(standardDays), 0, RoundingMode.HALF_UP));
        recalcTotals(row, rules, taxPolicy);
    }

    private static BigDecimal otAmountOf(BigDecimal hours, BigDecimal hourly, BigDecimal rate) {
        return hours.multiply(hourly).multiply(rate).setScale(0, RoundingMode.HALF_UP);
    }

    // Bước 4-8: tổng thu nhập -> bảo hiểm -> thuế TNCN -> khấu trừ khác -> thực nhận.
    // Dùng chung cho cả tính mới lẫn sửa tay phụ cấp/thưởng/khấu trừ.
    void recalcTotals(Payroll row, SalaryRuleSnapshot rules) {
        LocalDate periodEnd = periodEnd(row.getPeriod());
        recalcTotals(row, rules, taxPolicyService.snapshot(periodEnd).orElse(null));
    }

    void recalcTotals(Payroll row, SalaryRuleSnapshot rules, TaxPolicySnapshot taxPolicy) {
        BigDecimal allowance = orZero(row.getAllowance());
        BigDecimal bonus = orZero(row.getBonus());
        row.setAllowance(allowance);
        row.setBonus(bonus);
        BigDecimal ot = orZero(row.getOtAmount());
        BigDecimal total = row.getAttendanceSalary().add(ot).add(allowance).add(bonus);
        row.setTotalIncome(total);

        Employee emp = row.getEmployee();
        boolean probation = emp.getContractType() == ContractType.PROBATION;
        BigDecimal insurance = insuranceOf(emp, row.getWorkDays(), row.getStandardDays(), rules);
        row.setInsuranceBase(insuranceBaseOf(emp, rules));
        row.setInsuranceDeduction(insurance);

        // Đ.26 NĐ 253/2026/NĐ-CP: tiền làm thêm giờ trả đúng mức luật (150%/200%/300%
        // — Đ.98 BLLĐ 2019) được miễn thuế TOÀN BỘ; chỉ phần trả vượt mức luật mới chịu
        // thuế (Đ.26.3). Hệ thống luôn trả đúng mức luật nên trừ toàn bộ tiền làm thêm
        // khỏi thu nhập chịu thuế. (Tiền làm thêm cũng không tính đóng BHXH/BHYT/BHTN.)
        BigDecimal taxableBase = total.subtract(ot);
        BigDecimal pit;
        BigDecimal taxable = BigDecimal.ZERO;
        if (probation) {
            // thử việc: khấu trừ theo cấu hình payroll.tax.probation-* (NĐ 253/2026/NĐ-CP)
            BigDecimal probationThreshold = rules.value(SalaryRuleKey.TAX_PROBATION_THRESHOLD,
                    payrollProperties.getTax().getProbationThreshold());
            BigDecimal probationRate = rules.value(SalaryRuleKey.TAX_PROBATION_RATE,
                    payrollProperties.getTax().getProbationRate());
            pit = taxableBase.compareTo(probationThreshold) >= 0
                    ? taxableBase.multiply(probationRate).setScale(0, RoundingMode.HALF_UP)
                    : BigDecimal.ZERO;
        } else {
            // thu nhập tính thuế = tổng - tiền làm thêm miễn thuế - BH - giảm trừ gia cảnh
            // (Đ.8-10 Luật 109/2025/QH15)
            int dependents = emp.getDependentsCount() == null ? 0 : emp.getDependentsCount();
            BigDecimal selfDeduction = rules.value(SalaryRuleKey.TAX_SELF_DEDUCTION,
                    payrollProperties.getTax().getSelfDeduction());
            BigDecimal dependentDeduction = rules.value(SalaryRuleKey.TAX_DEPENDENT_DEDUCTION,
                    payrollProperties.getTax().getDependentDeduction());
            taxable = taxableBase.subtract(insurance)
                    .subtract(selfDeduction)
                    .subtract(dependentDeduction.multiply(BigDecimal.valueOf(dependents)));
            if (taxable.compareTo(BigDecimal.ZERO) < 0) {
                taxable = BigDecimal.ZERO;
            }
            // Biểu thuế trong DB được ưu tiên; chỉ fallback YAML khi chưa có policy hiệu lực.
            pit = taxPolicy != null && taxPolicy.hasBrackets()
                    ? progressiveTax(taxable, taxPolicy.brackets())
                    : progressiveTax(taxable);
        }
        row.setTaxableIncome(taxable);
        row.setPitAmount(pit);

        // khấu trừ khác không quá tỷ lệ cấu hình trên phần còn lại sau BH + thuế (Đ.102 BLLĐ 2019)
        BigDecimal other = orZero(row.getOtherDeduction());
        BigDecimal afterTax = total.subtract(insurance).subtract(pit);
        BigDecimal maxOtherRate = rules.value(SalaryRuleKey.TAX_MAX_OTHER_DEDUCTION_RATE,
                payrollProperties.getTax().getMaxOtherDeductionRate());
        BigDecimal maxOther = afterTax.multiply(maxOtherRate)
                .setScale(0, RoundingMode.HALF_UP);
        if (other.compareTo(maxOther) > 0) {
            throw new AppException("DEDUCTION_OVER_LIMIT",
                    "Khấu trừ khác vượt %s%% lương sau bảo hiểm và thuế (tối đa %s)"
                            .formatted(percentOf(maxOtherRate), maxOther),
                    HttpStatus.BAD_REQUEST);
        }
        row.setOtherDeduction(other);
        row.setNetSalary(total.subtract(insurance).subtract(pit).subtract(other));
    }

    // Lương làm căn cứ đóng BH (snapshot hiển thị): ưu tiên lương đóng BH khai riêng,
    // mặc định lương cơ bản; kẹp sàn/trần BHXH-BHYT theo cấu hình (BHTN có trần riêng theo vùng).
    private BigDecimal insuranceBaseOf(Employee emp, SalaryRuleSnapshot rules) {
        return clamp(rawInsuranceSalary(emp),
                insuranceFloor(rules),
                insuranceBhxhBhytCap(rules));
    }

    private BigDecimal insuranceFloor(SalaryRuleSnapshot rules) {
        return rules.value(SalaryRuleKey.INSURANCE_FLOOR,
                payrollProperties.getInsurance().getFloor());
    }

    private BigDecimal insuranceBhxhBhytCap(SalaryRuleSnapshot rules) {
        return rules.value(SalaryRuleKey.INSURANCE_BHXH_BHYT_CAP,
                payrollProperties.getInsurance().getBhxhBhytCap());
    }

    private BigDecimal rawInsuranceSalary(Employee emp) {
        return emp.getInsuranceSalary() != null ? emp.getInsuranceSalary() : emp.getBaseSalary();
    }

    private static BigDecimal clamp(BigDecimal value, BigDecimal floor, BigDecimal cap) {
        if (value.compareTo(floor) < 0) {
            return floor;
        }
        if (value.compareTo(cap) > 0) {
            return cap;
        }
        return value;
    }

    // Trần BHTN = bhtn-cap-multiplier x LTTV tháng của vùng
    // (Luật Việc làm; NĐ 293/2025/NĐ-CP).
    private BigDecimal bhtnCap(SalaryRuleSnapshot rules) {
        BigDecimal minimumWage = rules.minimumWage(payrollProperties.getRegion(),
                payrollProperties.minimumWage());
        BigDecimal multiplier = rules.value(SalaryRuleKey.INSURANCE_BHTN_CAP_MULTIPLIER,
                payrollProperties.getInsurance().getBhtnCapMultiplier());
        return minimumWage.multiply(multiplier);
    }

    // Người lao động đóng BHXH+BHYT và BHTN theo tỷ lệ cấu hình trên lương đóng BH
    // (kẹp sàn/trần). Không đóng khi: thử việc (chưa thuộc đối tượng BHXH bắt buộc)
    // hoặc nghỉ không hưởng lương từ số ngày cấu hình trở lên trong tháng (NĐ 145/2020/NĐ-CP).
    // Tiền làm thêm giờ không thuộc lương đóng BH nên không ảnh hưởng mức đóng.
    private BigDecimal insuranceOf(Employee emp, BigDecimal workDays, int standardDays,
            SalaryRuleSnapshot rules) {
        if (emp.getContractType() == ContractType.PROBATION) {
            return BigDecimal.ZERO;
        }
        BigDecimal unpaid = BigDecimal.valueOf(standardDays).subtract(
                workDays == null ? BigDecimal.ZERO : workDays);
        int unpaidDaysNoInsurance = rules.intValue(
                SalaryRuleKey.INSURANCE_UNPAID_DAYS_NO_INSURANCE,
                payrollProperties.getInsurance().getUnpaidDaysNoInsurance());
        if (unpaid.compareTo(BigDecimal.valueOf(unpaidDaysNoInsurance)) >= 0) {
            return BigDecimal.ZERO;
        }
        BigDecimal raw = rawInsuranceSalary(emp);
        BigDecimal floor = insuranceFloor(rules);
        BigDecimal bhxhBhyt = clamp(raw,
                floor,
                insuranceBhxhBhytCap(rules))
                .multiply(rules.value(SalaryRuleKey.INSURANCE_BHXH_BHYT_RATE,
                        payrollProperties.getInsurance().getBhxhBhytRate()));
        BigDecimal bhtn = clamp(raw,
                floor,
                bhtnCap(rules))
                .multiply(rules.value(SalaryRuleKey.INSURANCE_BHTN_RATE,
                        payrollProperties.getInsurance().getBhtnRate()));
        return bhxhBhyt.add(bhtn).setScale(0, RoundingMode.HALF_UP);
    }

    // Thuế TNCN lũy tiến từng phần theo biểu thuế đang hiệu lực trong DB.
    // Fallback payroll.tax.brackets chỉ dùng khi chưa có policy nào hiệu lực.
    BigDecimal progressiveTax(BigDecimal taxable) {
        return progressiveTax(taxable, defaultTaxBrackets());
    }

    BigDecimal progressiveTax(BigDecimal taxable, List<TaxPolicySnapshot.Bracket> brackets) {
        if (taxable == null || taxable.signum() <= 0 || brackets == null || brackets.isEmpty()) {
            return BigDecimal.ZERO;
        }
        BigDecimal tax = BigDecimal.ZERO;
        for (TaxPolicySnapshot.Bracket bracket : brackets) {
            if (taxable.compareTo(bracket.lowerBound()) <= 0) {
                break;
            }
            BigDecimal upper = bracket.upperBound() == null ? taxable : bracket.upperBound();
            BigDecimal inBracket = taxable.min(upper).subtract(bracket.lowerBound());
            if (inBracket.signum() > 0) {
                tax = tax.add(inBracket.multiply(bracket.rate()));
            }
        }
        return tax.setScale(0, RoundingMode.HALF_UP);
    }

    // Chuyển cấu hình YAML thành cùng cấu trúc bậc để dùng chung một công thức.
    private List<TaxPolicySnapshot.Bracket> defaultTaxBrackets() {
        List<TaxPolicySnapshot.Bracket> brackets = new ArrayList<>();
        BigDecimal lower = BigDecimal.ZERO;
        int order = 1;
        for (PayrollProperties.TaxBracket bracket : payrollProperties.getTax().getBrackets()) {
            BigDecimal upper = bracket.getUpTo() == null
                    ? null
                    : BigDecimal.valueOf(bracket.getUpTo());
            brackets.add(new TaxPolicySnapshot.Bracket(order++, lower, upper, bracket.getRate()));
            lower = upper;
        }
        return brackets;
    }

    private BigDecimal orZero(BigDecimal value) {
        return value == null ? BigDecimal.ZERO : value;
    }

    // ==================== Duyệt & chi lương ====================

    private void approveRows(YearMonth ym) {
        List<Payroll> rows = payrollRepository.findByPeriodOrderByIdAsc(ym.toString());
        if (rows.isEmpty()) {
            throw new AppException("EMPTY_PAYROLL",
                    "Chưa tính lương tháng %s".formatted(ym), HttpStatus.BAD_REQUEST);
        }
        if (rows.stream().anyMatch(r -> r.getStatus() != PayrollStatus.DRAFT)) {
            throw new AppException("PAYROLL_LOCKED",
                    "Bảng lương tháng %s đã chốt".formatted(ym), HttpStatus.CONFLICT);
        }
        rows.forEach(r -> r.setStatus(PayrollStatus.APPROVED));
        payrollRepository.saveAll(rows);
    }

    private void markPaidRows(YearMonth ym) {
        List<Payroll> rows = payrollRepository.findByPeriodOrderByIdAsc(ym.toString());
        if (rows.isEmpty() || rows.stream().anyMatch(r -> r.getStatus() != PayrollStatus.APPROVED)) {
            throw new AppException("PAYROLL_NOT_APPROVED",
                    "Bảng lương tháng %s chưa duyệt".formatted(ym), HttpStatus.CONFLICT);
        }
        Instant now = Instant.now();
        rows.forEach(r -> {
            r.setStatus(PayrollStatus.PAID);
            r.setPaidAt(now);
        });
        payrollRepository.saveAll(rows);
    }

    // kỳ đã có dòng APPROVED/PAID thì không được tính lại (khóa sổ)
    private void requireDraft(String period) {
        if (payrollRepository.existsByPeriodAndStatusIn(period,
                List.of(PayrollStatus.APPROVED, PayrollStatus.PAID))) {
            throw new AppException("PAYROLL_LOCKED",
                    "Bảng lương tháng %s đã chốt, không tính lại".formatted(period), HttpStatus.CONFLICT);
        }
    }

    // ==================== Bảng lương & tiện ích ====================

    private PayrollTableResponse buildTable(YearMonth ym, int standardDays) {
        SalaryRuleSnapshot rules = salaryRuleService.snapshot(ym.atEndOfMonth());
        List<PayrollRowResponse> rows = payrollRepository.findByPeriodOrderByIdAsc(ym.toString())
                .stream().map(row -> toRow(row, rules)).toList();
        BigDecimal totalNet = rows.stream()
                .map(PayrollRowResponse::netSalary)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        boolean locked = payrollRepository.existsByPeriodAndStatusIn(ym.toString(),
                List.of(PayrollStatus.APPROVED, PayrollStatus.PAID));
        return new PayrollTableResponse(ym.toString(), standardDays, locked, rows, totalNet,
                notesOf(ym, rows));
    }

    PayrollRowResponse toRow(Payroll row, SalaryRuleSnapshot rules) {
        Employee emp = row.getEmployee();
        boolean probation = emp.getContractType() == ContractType.PROBATION;
        int dependentsCount = emp.getDependentsCount() == null ? 0 : emp.getDependentsCount();
        BigDecimal selfDeduction = probation
                ? BigDecimal.ZERO
                : rules.value(SalaryRuleKey.TAX_SELF_DEDUCTION,
                        payrollProperties.getTax().getSelfDeduction());
        BigDecimal dependentDeduction = probation
                ? BigDecimal.ZERO
                : rules.value(SalaryRuleKey.TAX_DEPENDENT_DEDUCTION,
                        payrollProperties.getTax().getDependentDeduction())
                        .multiply(BigDecimal.valueOf(dependentsCount));
        return new PayrollRowResponse(row.getId(), emp.getId(), emp.getCode(), emp.getFullName(),
                row.getBaseSalary(), row.getStandardDays(), row.getWorkDays(),
                row.getAttendanceSalary(), row.getOtHours(), row.getOtAmount(),
                row.getAllowance(), row.getBonus(),
                row.getTotalIncome(), row.getInsuranceBase(), row.getInsuranceDeduction(),
                selfDeduction, dependentDeduction, dependentsCount, probation,
                row.getTaxableIncome(), row.getPitAmount(), row.getOtherDeduction(),
                row.getNetSalary(), row.getStatus());
    }

    // Ghi chú nghiệp vụ hiển thị kèm bảng lương khi tháng có phát sinh giờ làm thêm:
    // nhắc phạm vi tiền làm thêm của UC19 (chỉ ban ngày, đúng hệ số luật) và cách nộp
    // thuế (miễn thuế khi trả đúng mức luật), tránh nhập tay vào ô thưởng (bị tính thuế đủ).
    private List<String> notesOf(YearMonth ym, List<PayrollRowResponse> rows) {
        BigDecimal otHours = rows.stream()
                .map(row -> orZero(row.otHours()))
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        if (otHours.signum() <= 0) {
            return List.of();
        }
        SalaryRuleSnapshot rules = salaryRuleService.snapshot(ym.atEndOfMonth());
        return List.of(("Chấm công tháng %s có %s giờ làm thêm ban ngày đã tính vào cột tiền "
                + "làm thêm (ngày thường x%s%%, nghỉ hằng tuần x%s%%, lễ x%s%%). Tiền "
                + "làm thêm trả đúng mức luật được miễn thuế TNCN (Đ.26 NĐ 253/2026/NĐ-CP) "
                + "— không nhập tay vào ô thưởng (sẽ bị tính thuế đủ). Làm việc/làm thêm "
                + "ban đêm (22h-6h, Đ.106 BLLĐ 2019) chưa thuộc phạm vi UC19, cần chi trả riêng")
                        .formatted(ym, otHours.stripTrailingZeros().toPlainString(),
                                percentOf(rules.value(SalaryRuleKey.OVERTIME_NORMAL_RATE,
                                        payrollProperties.getOvertime().getNormalRate())),
                                percentOf(rules.value(SalaryRuleKey.OVERTIME_WEEKLY_REST_RATE,
                                        payrollProperties.getOvertime().getWeeklyRestRate())),
                                percentOf(rules.value(SalaryRuleKey.OVERTIME_HOLIDAY_RATE,
                                        payrollProperties.getOvertime().getHolidayRate()))));
    }

    private static String percentOf(BigDecimal rate) {
        return rate.multiply(BigDecimal.valueOf(100)).stripTrailingZeros().toPlainString();
    }

    // mẫu số chia lương ngày: ngày công chuẩn của tháng (lưu ở attendance_months,
    // chưa có thì tự tính theo ngày nghỉ hằng tuần — AttendanceCalendarService)
    private int standardDaysOf(YearMonth ym) {
        return attendanceCalendarService.monthCalendar(ym).standardDays();
    }

    private Map<String, Attendance> attendanceMap(YearMonth ym) {
        return attendanceRepository.findByWorkDateBetween(ym.atDay(1), ym.atEndOfMonth()).stream()
                .collect(Collectors.toMap(
                        a -> a.getEmployee().getId() + "|" + a.getWorkDate(),
                        Function.identity(), (a, b) -> a));
    }

    private YearMonth parseMonth(String month) {
        if (month == null || month.isBlank()) {
            throw new AppException("MONTH_REQUIRED", "Vui lòng chọn kỳ lương",
                    HttpStatus.BAD_REQUEST);
        }
        try {
            return YearMonth.parse(month.trim());
        } catch (Exception e) {
            throw new AppException("INVALID_MONTH",
                    "Kỳ lương phải dạng yyyy-MM (ví dụ 2026-09)", HttpStatus.BAD_REQUEST);
        }
    }

    // Quy tắc lương áp theo ngày cuối kỳ: thay đổi trong tháng có hiệu lực ngay tháng đó.
    private LocalDate periodEnd(String period) {
        try {
            return YearMonth.parse(period).atEndOfMonth();
        } catch (Exception e) {
            throw new AppException("INVALID_MONTH",
                    "Kỳ lương phải dạng yyyy-MM (ví dụ 2026-09)", HttpStatus.BAD_REQUEST);
        }
    }
}
