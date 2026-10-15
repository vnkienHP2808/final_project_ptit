package com.smallbizmanager.backend.service;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.DayOfWeek;
import java.time.LocalDate;
import java.time.YearMonth;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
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
import com.smallbizmanager.backend.dto.response.PayslipResponse;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.entity.AttendancePeriod;
import com.smallbizmanager.backend.entity.CostAllocation;
import com.smallbizmanager.backend.entity.LeaveRequest;
import com.smallbizmanager.backend.entity.Payroll;
import com.smallbizmanager.backend.entity.PayrollAdjustment;
import com.smallbizmanager.backend.entity.PublicHoliday;
import com.smallbizmanager.backend.entity.SalaryRule;
import com.smallbizmanager.backend.entity.User;
import com.smallbizmanager.backend.enums.ContractType;
import com.smallbizmanager.backend.enums.CoefficientBase;
import com.smallbizmanager.backend.enums.PayBasis;
import com.smallbizmanager.backend.enums.Region;
import com.smallbizmanager.backend.enums.RunType;
import com.smallbizmanager.backend.enums.LeaveStatus;
import com.smallbizmanager.backend.enums.LeaveType;
import com.smallbizmanager.backend.enums.PayrollStatus;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.AttendanceRepository;
import com.smallbizmanager.backend.repository.AttendancePeriodRepository;
import com.smallbizmanager.backend.repository.BonusRepository;
import com.smallbizmanager.backend.repository.CostAllocationRepository;
import com.smallbizmanager.backend.repository.EmployeeAdvanceRepository;
import com.smallbizmanager.backend.repository.KpiRecordRepository;
import com.smallbizmanager.backend.repository.PayrollCustomItemRepository;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.LeaveRequestRepository;
import com.smallbizmanager.backend.repository.PayrollAdjustmentRepository;
import com.smallbizmanager.backend.repository.PayrollRepository;
import com.smallbizmanager.backend.repository.ProductionRecordRepository;
import com.smallbizmanager.backend.repository.PublicHolidayRepository;
import com.smallbizmanager.backend.repository.RevenueRecordRepository;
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
    AttendancePeriodRepository attendancePeriodRepository;
    PayrollAdjustmentRepository payrollAdjustmentRepository;
    EmployeeRepository employeeRepository;
    AttendanceRepository attendanceRepository;
    LeaveRequestRepository leaveRequestRepository;
    SalaryRuleRepository salaryRuleRepository;
    PublicHolidayRepository publicHolidayRepository;
    ProductionRecordRepository productionRecordRepository;
    RevenueRecordRepository revenueRecordRepository;
    EmployeeAdvanceRepository advanceRepository;
    BonusRepository bonusRepository;
    KpiRecordRepository kpiRecordRepository;
    PayrollCustomItemRepository customItemRepository;
    CostAllocationRepository costAllocationRepository;
    UserRepository userRepository;

    // Toàn bộ tham số tính lương đọc từ salary_rules để luật đổi không phải sửa code.
    // minWages: lương tối thiểu từng vùng (key VUNG_I..VUNG_IV) — suy ra trần BHTN
    // (20x) và sàn đóng BH theo vùng làm việc của nhân viên.
    record Rules(
        // Ngày công chuẩn ĐỘNG của kỳ = số ngày trong tháng trừ ngày nghỉ hằng tuần
        // (tháng 28 ngày → 24, 30 ngày → 26, 31 ngày → 27 khi nghỉ 1 ngày/tuần)
        BigDecimal workdaysDivisor,
        BigDecimal otMultiplier,
        BigDecimal holidayMultiplier,
        BigDecimal weekendMultiplier,
        BigDecimal nightMultiplier,
        BigDecimal nightOtExtra,
        BigDecimal otMonthCap,
        BigDecimal otYearCap,
        BigDecimal hoursPerDay,
        BigDecimal vangLaiThreshold,
        BigDecimal vangLaiRate,
        BigDecimal nonResidentRate,
        BigDecimal bhxhRate,
        BigDecimal bhytRate,
        BigDecimal bhtnRate,
        BigDecimal insuranceCap,
        Map<String, BigDecimal> minWages,
        Map<String, BigDecimal> minWageHours,
        BigDecimal allowanceTotal,
        BigDecimal lunchAllowance,
        BigDecimal lunchExemptCap,
        BigDecimal selfDeduction,
        BigDecimal dependentDeduction,
        List<PitBracket> pitBrackets,
        // Ngày nghỉ hằng tuần do doanh nghiệp chọn (mặc định Chủ nhật — Đ111 BLLĐ)
        DayOfWeek weeklyRestDay,
        // Trần OT năm cho ngành đặc thù (300 giờ thay vì 200)
        BigDecimal otYearCapSpecial,
        // Phụ cấp tính đóng BHXH (nặng nhọc, thâm niên, khu vực... — QĐ 595)
        BigDecimal insurableAllowances,
        // Ngày trả lương của tháng sau + lãi chậm trả %/năm
        int paymentDay,
        BigDecimal lateAnnualRate,
        // Lương cơ sở nhà nước (mốc tính lương hệ số + trần BH 20 lần)
        BigDecimal stateBaseSalary,
        // Đơn giá 1 điểm KPI quy ra tiền thưởng (0 = chưa áp dụng KPI tiền)
        BigDecimal kpiUnit,
        // Tỉ lệ BHXH/BHYT/BHTN người sử dụng lao động đóng (trích chi phí, theo dõi 338):
        // BHXH hưu trí-tử tuất 14% + ốm đau-thai sản 3% + BHYT 3% + TNLĐ-BNN 0,5%
        // trên cùng căn cứ trần 20 lần lương cơ sở; BHTN 1% trên trần 20 lần tối thiểu vùng
        BigDecimal bhxhErRate,
        BigDecimal bhxhOsErRate,
        BigDecimal bhytErRate,
        BigDecimal tnldErRate,
        BigDecimal bhtnErRate
    ) {}

    record PitBracket(BigDecimal upperBound, BigDecimal rate) {}

    // Tính / tính lại bảng lương tháng (lưu DRAFT). Kỳ đã chốt thì không cho tính lại.
    @Transactional
    public PayrollTableResponse calculate(String monthParam) {
        return calculate(monthParam, RunType.OFFICIAL);
    }

    // Lượt tính trong kỳ: OFFICIAL (mặc định) hoặc ADVANCE (tạm ứng giữa tháng:
    // chi trước các khoản ứng đã ghi nhận, không BH/thuế; kỳ chính trừ lại)
    @Transactional
    public PayrollTableResponse calculate(String monthParam, RunType runType) {
        RunType run = runType == null ? RunType.OFFICIAL : runType;
        YearMonth month = parseMonth(monthParam);
        requirePastMonth(month);
        String period = month.toString();
        // Chỉ tính lương khi chấm công tháng đó đã chốt — số liệu chưa khóa không làm căn cứ trả lương
        boolean attendanceFinalized = attendancePeriodRepository.findById(period)
                .map(AttendancePeriod::isFinalized).orElse(false);
        if (!attendanceFinalized) {
            throw new AppException("ATTENDANCE_NOT_FINALIZED",
                    "Vui lòng chốt bảng chấm công trước khi tính lương", HttpStatus.BAD_REQUEST);
        }
        if (payrollRepository.existsByPeriodAndRunTypeAndStatusIn(period, run, FINAL_STATUSES)) {
            throw new AppException("PAYROLL_ALREADY_FINALIZED",
                    "Bảng lương kỳ này đã chốt, muốn sửa hãy tạo phiếu điều chỉnh", HttpStatus.CONFLICT);
        }

        Rules rules = loadRules(month.atEndOfMonth());
        LocalDate firstDay = month.atDay(1);
        LocalDate lastDay = month.atEndOfMonth();
        DayOfWeek restDay = rules.weeklyRestDay();

        // Lượt tạm ứng: chỉ chi các khoản ứng đã ghi nhận, không BH/thuế
        if (run == RunType.ADVANCE) {
            return calculateAdvance(month, period, rules);
        }

        Map<Long, BigDecimal[]> attendance = attendanceMap(firstDay, lastDay, restDay);
        HolidayOffs offs = holidayOffs(firstDay, lastDay, restDay);
        Map<Long, ProductionRecordRepository.PieceTotalRow> pieceMap = new HashMap<>();
        for (ProductionRecordRepository.PieceTotalRow row
                : productionRecordRepository.sumPieceByPeriod(firstDay, lastDay)) {
            pieceMap.put(row.getEmployeeId(), row);
        }
        Map<Long, BigDecimal> revenueMap = new HashMap<>();
        for (RevenueRecordRepository.RevenueTotalRow row
                : revenueRecordRepository.sumRevenueByPeriod(firstDay, lastDay)) {
            revenueMap.put(row.getEmployeeId(), orZero(row.getRevenueTotal()));
        }
        Map<Long, BigDecimal> advanceMap = new HashMap<>();
        for (EmployeeAdvanceRepository.AdvanceTotalRow row
                : advanceRepository.sumAdvancesByPeriod(period)) {
            advanceMap.put(row.getEmployeeId(), orZero(row.getAdvanceTotal()));
        }
        Map<Long, BigDecimal> bonusMap = new HashMap<>();
        for (BonusRepository.BonusTotalRow row : bonusRepository.sumBonusesByPeriod(period)) {
            bonusMap.put(row.getEmployeeId(), orZero(row.getBonusTotal()));
        }
        Map<Long, BigDecimal> kpiMap = new HashMap<>();
        for (KpiRecordRepository.KpiTotalRow row : kpiRecordRepository.sumKpiByPeriod(period)) {
            kpiMap.put(row.getEmployeeId(), orZero(row.getKpiTotal()));
        }
        Map<Long, BigDecimal> customMap = new HashMap<>();
        Map<Long, BigDecimal> customInsurableMap = new HashMap<>();
        for (PayrollCustomItemRepository.CustomTotalRow row
                : customItemRepository.sumCustomByPeriod(period)) {
            customMap.put(row.getEmployeeId(), orZero(row.getCustomTotal()));
            customInsurableMap.put(row.getEmployeeId(), orZero(row.getInsurableTotal()));
        }
        Map<Long, Long> stoppageMap = stoppageDaysMap(firstDay, lastDay, restDay);

        List<String> tableWarnings = new ArrayList<>();
        List<Payroll> saved = new ArrayList<>();
        for (Employee employee : activeEmployees(firstDay, lastDay)) {
            BigDecimal[] att = attendance.getOrDefault(employee.getId(),
                    new BigDecimal[]{BigDecimal.ZERO, BigDecimal.ZERO, BigDecimal.ZERO,
                            BigDecimal.ZERO, BigDecimal.ZERO, BigDecimal.ZERO,
                            BigDecimal.ZERO, BigDecimal.ZERO});
            long unpaid = offs.unpaidDays(employee.getId());
            long holidaysOff = offs.daysOff(employee.getId());

            Payroll payroll = payrollRepository
                    .findByEmployeeIdAndPeriodAndRunType(employee.getId(), period, RunType.OFFICIAL)
                    .orElseGet(() -> {
                        Payroll created = new Payroll();
                        created.setEmployee(employee);
                        created.setPeriod(period);
                        created.setRunType(RunType.OFFICIAL);
                        created.setStatus(PayrollStatus.DRAFT);
                        created.setOtherDeduction(BigDecimal.ZERO);
                        return created;
                    });
            if (payroll.getStatus() != PayrollStatus.DRAFT) {
                throw new AppException("PAYROLL_ALREADY_FINALIZED",
                        "Bảng lương kỳ này đã chốt, muốn sửa hãy tạo phiếu điều chỉnh", HttpStatus.CONFLICT);
            }

            // Lương chính = lương cơ bản / ngày công chuẩn × (công thường + công lễ nghỉ hưởng lương)
            payroll.setBaseSalary(vnd(orZero(employee.getBaseSalary())));
            PayBasis payBasis = employee.getPayBasis() == null ? PayBasis.MONTHLY : employee.getPayBasis();
            BigDecimal paidDays = att[0].add(BigDecimal.valueOf(holidaysOff));
            switch (payBasis) {
                case HOURLY, DAILY -> payByRate(payroll, employee, payBasis, rules, att, paidDays);
                case PIECE -> payByPiece(payroll, pieceMap.get(employee.getId()), holidaysOff, att, rules);
                case CONTRACT -> payByContract(payroll, employee, rules);
                case REVENUE -> payByRevenue(payroll, employee,
                        revenueMap.getOrDefault(employee.getId(), BigDecimal.ZERO), rules, paidDays);
                case COEFFICIENT -> payByCoefficient(payroll, employee, rules, att, paidDays);
                default -> payByMonth(payroll, rules, att, paidDays);
            }
            payroll.setBonusAmount(vnd(bonusMap.getOrDefault(employee.getId(), BigDecimal.ZERO)));
            payroll.setKpiAmount(vnd(kpiMap.getOrDefault(employee.getId(), BigDecimal.ZERO)));
            payroll.setCustomAmount(vnd(customMap.getOrDefault(employee.getId(), BigDecimal.ZERO)));
            payroll.setCustomInsurable(
                    vnd(customInsurableMap.getOrDefault(employee.getId(), BigDecimal.ZERO)));
            payroll.setAdvanceAmount(vnd(advanceMap.getOrDefault(employee.getId(), BigDecimal.ZERO)));
            long stoppageDays = stoppageMap.getOrDefault(employee.getId(), 0L);
            payroll.setStoppageAmount(vnd(stoppagePay(payroll.getBaseSalary(), employee.getRegion(), rules,
                    stoppageDays)));
            // Không có thu nhập nào trong kỳ (kể cả khoán/sản phẩm/lễ/CN/đêm/thưởng)
            // thì phụ cấp theo công cũng bằng 0 — tránh trả nguyên phụ cấp cho tháng
            // vắng toàn phần không lương/ốm/thai sản
            boolean noContribution = orZero(payroll.getAttendanceSalary())
                    .add(orZero(payroll.getOtAmount()))
                    .add(orZero(payroll.getHolidayAmount()))
                    .add(orZero(payroll.getWeekendAmount()))
                    .add(orZero(payroll.getNightAmount()))
                    .add(orZero(payroll.getStoppageAmount()))
                    .add(orZero(payroll.getBonusAmount()))
                    .add(orZero(payroll.getKpiAmount()))
                    .add(orZero(payroll.getCustomAmount())).signum() == 0;
            if (noContribution) {
                payroll.setAllowance(BigDecimal.ZERO);
            } else {
                payroll.setAllowance(vnd(rules.allowanceTotal()));
            }
            if (payroll.getOtherDeduction() == null) {
                payroll.setOtherDeduction(BigDecimal.ZERO);
            }

            BigDecimal totalOtHours = att[1].add(att[3]).add(att[5]);
            List<String> warnings = new ArrayList<>();
            settle(payroll, employee, rules, unpaid, warnings, totalOtHours);

            saved.add(payrollRepository.save(payroll));
        }
        purgeOrphanDrafts(period, RunType.OFFICIAL, saved.stream()
                .map(p -> p.getEmployee().getId())
                .collect(Collectors.toSet()));

        return toTable(month, saved, rules, false, tableWarnings);
    }

    // Lượt tạm ứng giữa tháng: mỗi người có khoản ứng đã ghi nhận thì 1 dòng chi
    // trước bằng đúng tổng ứng (không BH/thuế, không cộng công/OT/thưởng)
    PayrollTableResponse calculateAdvance(YearMonth month, String period, Rules rules) {
        Map<Long, BigDecimal> advanceMap = new HashMap<>();
        for (EmployeeAdvanceRepository.AdvanceTotalRow row
                : advanceRepository.sumAdvancesByPeriod(period)) {
            if (orZero(row.getAdvanceTotal()).signum() > 0) {
                advanceMap.put(row.getEmployeeId(), orZero(row.getAdvanceTotal()));
            }
        }
        if (advanceMap.isEmpty()) {
            throw new AppException("NO_ADVANCES",
                    "Kỳ này chưa ghi nhận khoản tạm ứng nào", HttpStatus.NOT_FOUND);
        }
        List<String> tableWarnings = new ArrayList<>();
        List<Payroll> saved = new ArrayList<>();
        for (Employee employee : activeEmployees(month.atDay(1), month.atEndOfMonth())) {
            BigDecimal advance = advanceMap.get(employee.getId());
            if (advance == null) {
                continue;
            }
            Payroll payroll = payrollRepository
                    .findByEmployeeIdAndPeriodAndRunType(employee.getId(), period, RunType.ADVANCE)
                    .orElseGet(() -> {
                        Payroll created = new Payroll();
                        created.setEmployee(employee);
                        created.setPeriod(period);
                        created.setRunType(RunType.ADVANCE);
                        created.setStatus(PayrollStatus.DRAFT);
                        created.setBaseSalary(BigDecimal.ZERO);
                        created.setAttendanceSalary(BigDecimal.ZERO);
                        created.setAllowance(BigDecimal.ZERO);
                        created.setOtherDeduction(BigDecimal.ZERO);
                        return created;
                    });
            if (payroll.getStatus() != PayrollStatus.DRAFT) {
                throw new AppException("PAYROLL_ALREADY_FINALIZED",
                        "Bảng tạm ứng kỳ này đã chốt, muốn sửa hãy tạo phiếu điều chỉnh",
                        HttpStatus.CONFLICT);
            }
            payroll.setAdvanceAmount(vnd(advance));
            payroll.setInsuranceDeduction(BigDecimal.ZERO);
            payroll.setBhtnAmount(BigDecimal.ZERO);
            payroll.setEmployerInsurance(BigDecimal.ZERO);
            payroll.setNetSalary(vnd(advance));
            saved.add(payrollRepository.save(payroll));
        }
        purgeOrphanDrafts(period, RunType.ADVANCE, saved.stream()
                .map(p -> p.getEmployee().getId())
                .collect(Collectors.toSet()));
        return toTable(month, saved, rules, false, tableWarnings);
    }

    // Lương hệ số = hệ số × mốc (lương cơ sở hoặc tối thiểu vùng), sau đó tính
    // công/OT/lễ/CN/đêm như lương tháng trên lương tháng đã quy đổi
    void payByCoefficient(Payroll payroll, Employee employee, Rules rules,
            BigDecimal[] att, BigDecimal paidDays) {
        if (employee.getSalaryCoefficient() == null
                || employee.getSalaryCoefficient().signum() <= 0) {
            payroll.setBaseSalary(BigDecimal.ZERO);
            payroll.setAttendanceSalary(BigDecimal.ZERO);
            payroll.setOtAmount(BigDecimal.ZERO);
            payroll.setHolidayAmount(BigDecimal.ZERO);
            payroll.setWeekendAmount(BigDecimal.ZERO);
            payroll.setNightAmount(BigDecimal.ZERO);
            return;
        }
        BigDecimal ref = CoefficientBase.REGION_MIN
                .equals(employee.getCoefficientBase())
                        ? minWageOf(rules, employee.getRegion())
                        : rules.stateBaseSalary();
        payroll.setBaseSalary(vnd(employee.getSalaryCoefficient().multiply(ref)));
        payByMonth(payroll, rules, att, paidDays);
    }

    // Xem bảng lương 1 kỳ (mặc định lượt chính thức)
    @Transactional(readOnly = true)
    public PayrollTableResponse getTable(String monthParam) {
        return getTable(monthParam, RunType.OFFICIAL);
    }

    @Transactional(readOnly = true)
    public PayrollTableResponse getTable(String monthParam, RunType runType) {
        YearMonth month = parseMonth(monthParam);
        RunType run = runType == null ? RunType.OFFICIAL : runType;
        List<Payroll> rows = payrollRepository.findByPeriodAndRunTypeOrderById(
                month.toString(), run);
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
                YearMonth.parse(payroll.getPeriod()).atEndOfMonth(), rules.weeklyRestDay());
        List<String> warnings = new ArrayList<>();
        BigDecimal[] att = attendanceMap(
                YearMonth.parse(payroll.getPeriod()).atDay(1),
                YearMonth.parse(payroll.getPeriod()).atEndOfMonth(), rules.weeklyRestDay())
                .getOrDefault(payroll.getEmployee().getId(),
                        new BigDecimal[]{BigDecimal.ZERO, BigDecimal.ZERO, BigDecimal.ZERO,
                                BigDecimal.ZERO, BigDecimal.ZERO, BigDecimal.ZERO,
                                BigDecimal.ZERO, BigDecimal.ZERO});
        // Dòng tạm ứng không BH/thuế nên bỏ qua tính thử như ở bảng lương
        if (!RunType.ADVANCE.equals(payroll.getRunType())) {
            settleDryRun(payroll, payroll.getEmployee(), rules, unpaid, warnings,
                    att[1].add(att[3]).add(att[5]));
        }
        return new PayrollDetailResponse(
                toRow(payroll, rules, warnings, att[0], att[1], att[2], att[4],
                        att[1].add(att[3]).add(att[5])),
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
        if (RunType.ADVANCE.equals(payroll.getRunType())) {
            // Dòng tạm ứng là ảnh của các khoản ứng đã ghi nhận: sửa tay ở đây rồi
            // tính lại sẽ đè bằng công thức lương chính (sai BH/thuế). Sửa qua
            // /api/advances rồi tính lại lượt tạm ứng.
            throw new AppException("PAYROLL_NOT_EDITABLE",
                    "Dòng tạm ứng không sửa tay, điều chỉnh qua quản lý tạm ứng rồi tính lại",
                    HttpStatus.CONFLICT);
        }
        if (request.contractCompletion() != null && (request.contractCompletion().signum() < 0
                || request.contractCompletion().compareTo(BigDecimal.valueOf(100)) > 0)) {
            throw new AppException("INVALID_COMPLETION",
                    "% hoàn thành khoán phải nằm trong khoảng 0–100", HttpStatus.BAD_REQUEST);
        }
        User editor = userRepository.getReferenceById(userId);

        logChange(payroll, "base_salary", payroll.getBaseSalary(), request.baseSalary(), request.reason(), editor,
                payroll::setBaseSalary);
        logChange(payroll, "attendance_salary", payroll.getAttendanceSalary(), request.attendanceSalary(),
                request.reason(), editor, payroll::setAttendanceSalary);
        logChange(payroll, "ot_amount", payroll.getOtAmount(), request.otAmount(),
                request.reason(), editor, payroll::setOtAmount);
        logChange(payroll, "holiday_amount", payroll.getHolidayAmount(), request.holidayAmount(),
                request.reason(), editor, payroll::setHolidayAmount);
        logChange(payroll, "weekend_amount", payroll.getWeekendAmount(), request.weekendAmount(),
                request.reason(), editor, payroll::setWeekendAmount);
        logChange(payroll, "night_amount", payroll.getNightAmount(), request.nightAmount(),
                request.reason(), editor, payroll::setNightAmount);
        logChange(payroll, "stoppage_amount", payroll.getStoppageAmount(), request.stoppageAmount(),
                request.reason(), editor, payroll::setStoppageAmount);
        logChange(payroll, "allowance", payroll.getAllowance(), request.allowance(),
                request.reason(), editor, payroll::setAllowance);
        logChange(payroll, "other_deduction", payroll.getOtherDeduction(), request.otherDeduction(),
                request.reason(), editor, payroll::setOtherDeduction);
        if (request.contractCompletion() != null) {
            logChange(payroll, "contract_completion", payroll.getContractCompletion(),
                    request.contractCompletion(), request.reason(), editor,
                    payroll::setContractCompletion);
            // % khoán đổi thì tính lại lương khoán từ mức khoán
            if (payroll.getEmployee() != null
                    && PayBasis.CONTRACT
                            .equals(payroll.getEmployee().getPayBasis())
                    && payroll.getEmployee().getPayRate() != null) {
                payroll.setAttendanceSalary(vnd(payroll.getEmployee().getPayRate()
                        .multiply(orZero(payroll.getContractCompletion()))
                        .divide(BigDecimal.valueOf(100), 10, RoundingMode.HALF_UP)));
            }
        }

        YearMonth month = YearMonth.parse(payroll.getPeriod());
        Rules rules = loadRules(month.atEndOfMonth());
        long unpaid = unpaidDaysOf(payroll.getEmployee().getId(), month.atDay(1), month.atEndOfMonth(),
                rules.weeklyRestDay());
        BigDecimal[] att = attendanceMap(month.atDay(1), month.atEndOfMonth(), rules.weeklyRestDay())
                .getOrDefault(payroll.getEmployee().getId(),
                        new BigDecimal[]{BigDecimal.ZERO, BigDecimal.ZERO, BigDecimal.ZERO,
                                BigDecimal.ZERO, BigDecimal.ZERO, BigDecimal.ZERO,
                                BigDecimal.ZERO, BigDecimal.ZERO});
        // Tạm ứng/thưởng/KPI/tùy chỉnh/ngừng việc phát sinh sau lần tính thì làm mới
        payroll.setAdvanceAmount(vnd(advanceTotalOf(payroll.getEmployee().getId(), payroll.getPeriod())));
        payroll.setBonusAmount(vnd(bonusTotalOf(payroll.getEmployee().getId(), payroll.getPeriod())));
        payroll.setKpiAmount(vnd(kpiTotalOf(payroll.getEmployee().getId(), payroll.getPeriod())));
        BigDecimal[] customs = customTotalsOf(
                payroll.getEmployee().getId(), payroll.getPeriod());
        payroll.setCustomAmount(vnd(customs[0]));
        payroll.setCustomInsurable(vnd(customs[1]));
        Map<Long, Long> stoppageMap = stoppageDaysMap(month.atDay(1), month.atEndOfMonth(),
                rules.weeklyRestDay());
        if (request.stoppageAmount() == null) {
            // Không sửa tay thì tính lại sàn ngừng việc; đã nhập tay thì giữ nguyên
            // (sàn Đ99 + phần thỏa thuận cao hơn, tính lại sẽ xóa phần cộng thêm)
            payroll.setStoppageAmount(vnd(stoppagePay(payroll.getBaseSalary(),
                    payroll.getEmployee().getRegion(), rules,
                    stoppageMap.getOrDefault(payroll.getEmployee().getId(), 0L))));
        }
        List<String> warnings = new ArrayList<>();
        settle(payroll, payroll.getEmployee(), rules, unpaid, warnings,
                att[1].add(att[3]).add(att[5]));
        payrollRepository.save(payroll);
        return getDetail(id);
    }

    // Chốt chặn dùng chung cho các khoản phát sinh theo kỳ (thưởng, tạm ứng, KPI,
    // khoản tùy chỉnh, doanh số, sản lượng): kỳ đã chốt lương chính thức thì không
    // nhận thêm/sửa/xóa phát sinh — tránh ghi nhận rồi lặng lẽ rớt khỏi bảng đã chốt.
    // Muốn bổ sung thì ghi vào kỳ lương sau (chưa có phiếu điều chỉnh sau chốt).
    public void requirePeriodEditable(String period) {
        if (period != null && payrollRepository.existsByPeriodAndRunTypeAndStatusIn(
                period, RunType.OFFICIAL, FINAL_STATUSES)) {
            throw new AppException("PAYROLL_ALREADY_FINALIZED",
                    "Bảng lương kỳ này đã chốt, ghi nhận khoản phát sinh vào kỳ lương sau",
                    HttpStatus.CONFLICT);
        }
    }

    // Xóa dòng nháp của người không thuộc kỳ (nghỉ việc/xóa sau khi tính, sửa
    // ngày vào/ra lùi về trước kỳ): tránh chốt/chi nhầm cho người không hưởng.
    // Dòng đã chốt (APPROVED/PAID) không đụng — tiền đã hứa thì giữ lịch sử.
    void purgeOrphanDrafts(String period, RunType run, java.util.Set<Long> activeIds) {
        for (Payroll row : payrollRepository.findByPeriodAndRunTypeOrderById(period, run)) {
            Long empId = row.getEmployee() == null ? null : row.getEmployee().getId();
            if (row.getStatus() == PayrollStatus.DRAFT
                    && (empId == null || !activeIds.contains(empId))) {
                payrollRepository.delete(row);
            }
        }
    }

    // Chốt lương cả kỳ (bước 18): DRAFT -> APPROVED
    @Transactional
    public PayrollTableResponse finalizePeriod(String monthParam) {
        return finalizePeriod(monthParam, RunType.OFFICIAL);
    }

    @Transactional
    public PayrollTableResponse finalizePeriod(String monthParam, RunType runType) {
        YearMonth month = parseMonth(monthParam);
        String period = month.toString();
        RunType run = runType == null ? RunType.OFFICIAL : runType;
        List<Payroll> rows = payrollRepository.findByPeriodAndRunTypeOrderById(period, run);
        if (rows.isEmpty()) {
            throw new AppException("PAYROLL_NOT_FOUND",
                    "Chưa có bảng lương kỳ này, hãy tính lương trước", HttpStatus.NOT_FOUND);
        }
        if (rows.stream().anyMatch(p -> FINAL_STATUSES.contains(p.getStatus()))) {
            throw new AppException("PAYROLL_ALREADY_FINALIZED",
                    "Bảng lương kỳ này đã chốt, muốn sửa hãy tạo phiếu điều chỉnh", HttpStatus.CONFLICT);
        }
        // Dòng nháp của người không thuộc kỳ (sửa ngày vào/ra sau khi tính) thì xóa
        // thay vì chốt theo — chốt là cam kết trả tiền
        java.util.Set<Long> activeIds = activeEmployees(month.atDay(1), month.atEndOfMonth())
                .stream().map(e -> e.getId())
                .collect(Collectors.toSet());
        purgeOrphanDrafts(period, run, activeIds);
        List<Payroll> targets = rows.stream()
                .filter(p -> p.getEmployee() != null && activeIds.contains(p.getEmployee().getId()))
                .toList();
        if (targets.isEmpty()) {
            throw new AppException("PAYROLL_NOT_FOUND",
                    "Chưa có bảng lương kỳ này, hãy tính lương trước", HttpStatus.NOT_FOUND);
        }
        for (Payroll payroll : targets) {
            payroll.setStatus(PayrollStatus.APPROVED);
        }
        payrollRepository.saveAll(targets);
        log.info("Đã chốt bảng lương kỳ {} lượt {} ({} dòng)", period, run, targets.size());
        return getTable(monthParam, run);
    }

    // Đánh dấu đã chi trả cả kỳ (APPROVED -> PAID, ghi nhận thời điểm trả)
    @Transactional
    public PayrollTableResponse markPaid(String monthParam) {
        return markPaid(monthParam, RunType.OFFICIAL);
    }

    @Transactional
    public PayrollTableResponse markPaid(String monthParam, RunType runType) {
        YearMonth month = parseMonth(monthParam);
        String period = month.toString();
        RunType run = runType == null ? RunType.OFFICIAL : runType;
        List<Payroll> rows = payrollRepository.findByPeriodAndRunTypeOrderById(period, run);
        if (rows.isEmpty()) {
            throw new AppException("PAYROLL_NOT_FOUND",
                    "Chưa có bảng lương kỳ này, hãy tính lương trước", HttpStatus.NOT_FOUND);
        }
        if (rows.stream().anyMatch(p -> p.getStatus() == PayrollStatus.PAID)) {
            throw new AppException("PAYROLL_ALREADY_PAID",
                    "Bảng lương kỳ này đã chi trả", HttpStatus.CONFLICT);
        }
        if (rows.stream().anyMatch(p -> p.getStatus() != PayrollStatus.APPROVED)) {
            throw new AppException("PAYROLL_NOT_APPROVED",
                    "Bảng lương phải chốt (APPROVED) trước khi chi trả", HttpStatus.CONFLICT);
        }
        java.time.Instant now = java.time.Instant.now();
        for (Payroll payroll : rows) {
            payroll.setStatus(PayrollStatus.PAID);
            payroll.setPaidAt(now);
        }
        payrollRepository.saveAll(rows);
        log.info("Đã chi trả bảng lương kỳ {} lượt {} ({} dòng)", period, run, rows.size());
        return getTable(monthParam, run);
    }

    // Phiếu lương 1 dòng: các khoản + kỳ hạn trả + ngày chậm + lãi chậm trả
    @Transactional(readOnly = true)
    public PayslipResponse payslip(Long id) {
        PayrollDetailResponse detail = getDetail(id);
        PayrollRowResponse row = detail.row();
        Payroll payroll = payrollRepository.findWithEmployeeById(id)
                .orElseThrow(() -> new AppException("PAYROLL_NOT_FOUND",
                        "Không tìm thấy dòng lương", HttpStatus.NOT_FOUND));
        Rules rules = loadRules(YearMonth.parse(payroll.getPeriod()).atEndOfMonth());
        LocalDate due = paymentDueDate(payroll.getPeriod(), rules.paymentDay());
        // Tạm ứng không có kỳ hạn trả/lãi chậm trả như lương chính (chi trước,
        // không BH/thuế) nên lãi luôn 0
        if (RunType.ADVANCE.equals(payroll.getRunType())) {
            return new PayslipResponse(
                    row.payrollId(), row.employeeCode(), row.fullName(), payroll.getPeriod(),
                    row.baseSalary(), row.mainSalary(), row.otAmount(), row.holidayAmount(),
                    row.weekendAmount(), row.nightAmount(), row.stoppageAmount(), row.bonusAmount(),
                    row.kpiAmount(), row.customAmount(),
                    row.advanceAmount(), row.allowance(), row.grossIncome(),
                    row.insuranceDeduction(), row.pitAmount(), row.netSalary(),
                    row.status(), due, 0, BigDecimal.ZERO, row.warnings());
        }
        LocalDate anchor = payroll.getPaidAt() == null
                ? LocalDate.now(ZONE)
                : payroll.getPaidAt().atZone(ZONE).toLocalDate();
        long lateDays = anchor.isAfter(due)
                ? java.time.temporal.ChronoUnit.DAYS.between(due, anchor) : 0;
        BigDecimal interest = lateDays == 0 ? BigDecimal.ZERO
                : vnd(orZero(row.netSalary()).multiply(rules.lateAnnualRate())
                        .divide(BigDecimal.valueOf(100), 10, RoundingMode.HALF_UP)
                        .divide(BigDecimal.valueOf(365), 10, RoundingMode.HALF_UP)
                        .multiply(BigDecimal.valueOf(lateDays)));
        return new PayslipResponse(
                row.payrollId(), row.employeeCode(), row.fullName(), payroll.getPeriod(),
                row.baseSalary(), row.mainSalary(), row.otAmount(), row.holidayAmount(),
                row.weekendAmount(), row.nightAmount(), row.stoppageAmount(), row.bonusAmount(),
                row.kpiAmount(), row.customAmount(),
                row.advanceAmount(), row.allowance(), row.grossIncome(),
                row.insuranceDeduction(), row.pitAmount(), row.netSalary(),
                row.status(), due, lateDays, interest, row.warnings());
    }

    // Kỳ hạn trả lương: ngày trả của tháng sau (mặc định mùng 5)
    static LocalDate paymentDueDate(String period, int paymentDay) {
        YearMonth month = YearMonth.parse(period).plusMonths(1);
        return month.atDay(Math.min(paymentDay, month.lengthOfMonth()));
    }

    // Xuất bảng lương Excel (bước 20)
    @Transactional(readOnly = true)
    public byte[] exportExcel(String monthParam) {
        PayrollTableResponse table = getTable(monthParam);
        try (Workbook workbook = new XSSFWorkbook();
                ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            Sheet sheet = workbook.createSheet("Bang luong " + table.month());
            String[] headers = {"STT", "Mã NV", "Họ tên", "Lương cơ bản", "Công", "Giờ OT", "Công lễ",
                    "Công nghỉ tuần", "Lương chính", "Tăng ca", "Lương lễ", "Lương nghỉ tuần", "Phụ trội đêm",
                    "Ngừng việc", "Thưởng", "Thưởng KPI", "Tùy chỉnh", "Tạm ứng", "Phụ cấp", "Tổng thu nhập",
                    "Bảo hiểm", "BH NSDLĐ", "Thu nhập chịu thuế", "Thuế TNCN", "Thực nhận", "Trạng thái"};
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
                excelRow.createCell(6).setCellValue(row.holidayDays() == null ? 0 : row.holidayDays().doubleValue());
                excelRow.createCell(7).setCellValue(row.weekendDays() == null ? 0 : row.weekendDays().doubleValue());
                money(excelRow, 8, row.mainSalary());
                money(excelRow, 9, row.otAmount());
                money(excelRow, 10, row.holidayAmount());
                money(excelRow, 11, row.weekendAmount());
                money(excelRow, 12, row.nightAmount());
                money(excelRow, 13, row.stoppageAmount());
                money(excelRow, 14, row.bonusAmount());
                money(excelRow, 15, row.kpiAmount());
                money(excelRow, 16, row.customAmount());
                money(excelRow, 17, row.advanceAmount());
                money(excelRow, 18, row.allowance());
                money(excelRow, 19, row.grossIncome());
                money(excelRow, 20, row.insuranceDeduction());
                money(excelRow, 21, row.employerInsurance());
                money(excelRow, 22, row.taxableIncome());
                money(excelRow, 23, row.pitAmount());
                money(excelRow, 24, row.netSalary());
                excelRow.createCell(25).setCellValue(row.status() == null ? "" : row.status().name());
            }
            Row total = sheet.createRow(rowIndex);
            total.createCell(2).setCellValue("Tổng thực nhận");
            money(total, 24, table.totalNet());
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

    // Xuất bút toán hạch toán chi phí lương: Nợ 622/641/642 – Có 334 (phải trả),
    // trích BH NLĐ + NSDLĐ Có 338, thuế TNCN Có 3335, chi trả Nợ 334 – Có 111/112,
    // tạm ứng quyết toán Nợ 334 – Có 141, kèm bảng phân bổ chi phí theo phòng
    @Transactional(readOnly = true)
    public byte[] exportAccounting(String monthParam) {
        PayrollTableResponse table = getTable(monthParam);
        BigDecimal gross = BigDecimal.ZERO;
        BigDecimal insurance = BigDecimal.ZERO;
        BigDecimal insuranceEr = BigDecimal.ZERO;
        BigDecimal pit = BigDecimal.ZERO;
        BigDecimal advance = BigDecimal.ZERO;
        Map<String, BigDecimal> grossByDept = new HashMap<>();
        for (PayrollRowResponse row : table.rows()) {
            gross = gross.add(orZero(row.grossIncome()));
            insurance = insurance.add(orZero(row.insuranceDeduction()));
            insuranceEr = insuranceEr.add(orZero(row.employerInsurance()));
            pit = pit.add(orZero(row.pitAmount()));
            advance = advance.add(orZero(row.advanceAmount()));
            String dept = row.department() == null || row.department().isBlank()
                    ? "(Chưa xếp phòng)" : row.department();
            grossByDept.put(dept, orZero(grossByDept.get(dept)).add(orZero(row.grossIncome())));
        }
        BigDecimal payable = gross.subtract(insurance).subtract(pit).subtract(advance);
        try (Workbook workbook = new XSSFWorkbook();
                ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            Sheet sheet = workbook.createSheet("Hach toan " + table.month());
            String[] headers = {"STT", "Nội dung", "Nợ", "Có", "Số tiền"};
            Row header = sheet.createRow(0);
            for (int i = 0; i < headers.length; i++) {
                header.createCell(i).setCellValue(headers[i]);
            }
            Object[][] lines = {
                    {1, "Chi phí lương phải trả (622/641/642)", "622/641/642", "334", gross},
                    {2, "Bảo hiểm NLĐ trích qua lương (338)", "334", "338", insurance},
                    {3, "BHXH/BHYT/BHTN NSDLĐ trích chi phí (338)", "622/641/642", "338", insuranceEr},
                    {4, "Thuế TNCN khấu trừ (3335)", "334", "3335", pit},
                    {5, "Tạm ứng quyết toán (141)", "334", "141", advance},
                    {6, "Chi trả lương còn lại (111/112)", "334", "111/112", payable},
            };
            int rowIndex = 1;
            for (Object[] line : lines) {
                Row r = sheet.createRow(rowIndex++);
                r.createCell(0).setCellValue((Integer) line[0]);
                r.createCell(1).setCellValue((String) line[1]);
                r.createCell(2).setCellValue((String) line[2]);
                r.createCell(3).setCellValue((String) line[3]);
                r.createCell(4).setCellValue(((BigDecimal) line[4]).doubleValue());
            }
            // Phân bổ chi phí lương theo phòng → đối tượng tập hợp
            List<CostAllocation> allocations =
                    costAllocationRepository.findAllByOrderByDepartmentAscCostObjectAsc();
            if (!allocations.isEmpty()) {
                Row section = sheet.createRow(rowIndex++);
                section.createCell(1).setCellValue("Phân bổ chi phí theo phòng ban");
                int seq = 7;
                for (Map.Entry<String, BigDecimal> entry : grossByDept.entrySet()) {
                    BigDecimal allocated = BigDecimal.ZERO;
                    for (CostAllocation allocation : allocations) {
                        if (!allocation.getDepartment().equalsIgnoreCase(entry.getKey())) {
                            continue;
                        }
                        BigDecimal amount = entry.getValue().multiply(allocation.getPercent())
                                .divide(BigDecimal.valueOf(100), 0, RoundingMode.HALF_UP);
                        allocated = allocated.add(amount);
                        Row r = sheet.createRow(rowIndex++);
                        r.createCell(0).setCellValue(seq++);
                        r.createCell(1).setCellValue("Phòng %s → %s (%s%%)".formatted(
                                entry.getKey(), allocation.getCostObject(),
                                allocation.getPercent().stripTrailingZeros().toPlainString()));
                        r.createCell(2).setCellValue(allocation.getCostObject());
                        r.createCell(3).setCellValue("622/641/642");
                        r.createCell(4).setCellValue(amount.doubleValue());
                    }
                    BigDecimal rest = entry.getValue().subtract(allocated);
                    if (rest.signum() > 0) {
                        Row r = sheet.createRow(rowIndex++);
                        r.createCell(0).setCellValue(seq++);
                        r.createCell(1).setCellValue(
                                "Phòng %s chưa phân bổ".formatted(entry.getKey()));
                        r.createCell(2).setCellValue("642");
                        r.createCell(3).setCellValue("622/641/642");
                        r.createCell(4).setCellValue(rest.doubleValue());
                    }
                }
            }
            for (int i = 0; i < headers.length; i++) {
                sheet.autoSizeColumn(i);
            }
            workbook.write(out);
            return out.toByteArray();
        } catch (IOException e) {
            throw new AppException("PAYROLL_EXPORT_FAILED",
                    "Xuất hạch toán thất bại, vui lòng thử lại", HttpStatus.INTERNAL_SERVER_ERROR);
        }
    }

    // Xuất tờ khai thuế TNCN kỳ: MST, tổng thu nhập, giảm trừ, chịu thuế, thuế đã khấu trừ
    @Transactional(readOnly = true)
    public byte[] exportTax(String monthParam) {
        YearMonth month = parseMonth(monthParam);
        List<Payroll> rows = payrollRepository.findByPeriodAndRunTypeOrderById(
                month.toString(), RunType.OFFICIAL);
        if (rows.isEmpty()) {
            throw new AppException("PAYROLL_NOT_FOUND",
                    "Chưa có bảng lương kỳ này, hãy tính lương trước", HttpStatus.NOT_FOUND);
        }
        Rules rules = loadRules(month.atEndOfMonth());
        // Tổng giờ OT từng người để miễn thuế OT đúng như khi tính lương (settle/toRow)
        Map<Long, BigDecimal[]> attendance =
                attendanceMap(month.atDay(1), month.atEndOfMonth(), rules.weeklyRestDay());
        try (Workbook workbook = new XSSFWorkbook();
                ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            Sheet sheet = workbook.createSheet("To khai TNCN " + month);
            String[] headers = {"STT", "Mã NV", "Họ tên", "MST cá nhân", "Tổng thu nhập",
                    "Bảo hiểm", "Giảm trừ gia cảnh", "Thu nhập chịu thuế", "Thuế đã khấu trừ"};
            Row header = sheet.createRow(0);
            for (int i = 0; i < headers.length; i++) {
                header.createCell(i).setCellValue(headers[i]);
            }
            int rowIndex = 1;
            for (Payroll payroll : rows) {
                Employee employee = payroll.getEmployee();
                int dependents = employee == null || employee.getDependents() == null
                        ? 0 : employee.getDependents();
                BigDecimal gross = grossOf(payroll);
                BigDecimal family = rules.selfDeduction().add(
                        rules.dependentDeduction().multiply(BigDecimal.valueOf(dependents)));
                // Cùng công thức thu nhập chịu thuế như khi tính lương (settle/toRow):
                // diện phẳng (không cư trú/vãng lai) tính trên toàn bộ thu nhập,
                // còn lại trừ BH, giảm trừ, OT/lễ/CN trong hạn mức, ăn trưa, làm đêm
                BigDecimal totalOtHours = BigDecimal.ZERO;
                if (employee != null) {
                    BigDecimal[] att = attendance.getOrDefault(employee.getId(),
                            new BigDecimal[]{BigDecimal.ZERO, BigDecimal.ZERO, BigDecimal.ZERO,
                                    BigDecimal.ZERO, BigDecimal.ZERO, BigDecimal.ZERO,
                                    BigDecimal.ZERO, BigDecimal.ZERO});
                    totalOtHours = att[1].add(att[3]).add(att[5]);
                }
                BigDecimal taxable;
                if (employee != null && Boolean.FALSE.equals(employee.getResident())
                        && !isOtExemptApplicable(employee, payroll.getPeriod())) {
                    taxable = gross;
                } else if (employee != null && Boolean.FALSE.equals(employee.getResident())) {
                    // Không cư trú từ 07/2026: trừ các khoản miễn như cư trú để hiển thị
                    taxable = gross.subtract(allowedOtExemption(payroll, rules, totalOtHours))
                            .subtract(lunchExempt(payroll, rules))
                            .subtract(orZero(payroll.getNightAmount()));
                } else if (isShortContract(employee)) {
                    // Vãng lai khấu trừ 10% trên tổng thu nhập nên hiển thị toàn bộ
                    taxable = gross;
                } else {
                    taxable = gross.subtract(orZero(payroll.getInsuranceDeduction()))
                            .subtract(family)
                            .subtract(allowedOtExemption(payroll, rules, totalOtHours))
                            .subtract(lunchExempt(payroll, rules))
                            .subtract(orZero(payroll.getNightAmount()));
                }
                BigDecimal withheld = gross.subtract(orZero(payroll.getInsuranceDeduction()))
                        .subtract(orZero(payroll.getOtherDeduction()))
                        .subtract(orZero(payroll.getAdvanceAmount()))
                        .subtract(orZero(payroll.getNetSalary())).max(BigDecimal.ZERO);
                Row r = sheet.createRow(rowIndex++);
                r.createCell(0).setCellValue(rowIndex - 1);
                r.createCell(1).setCellValue(employee == null ? "" : orEmpty(employee.getCode()));
                r.createCell(2).setCellValue(employee == null ? "" : orEmpty(employee.getFullName()));
                r.createCell(3).setCellValue(employee == null ? "" : orEmpty(employee.getPersonalTaxCode()));
                money(r, 4, vnd(gross));
                money(r, 5, orZero(payroll.getInsuranceDeduction()));
                money(r, 6, vnd(family));
                money(r, 7, vnd(taxable.max(BigDecimal.ZERO)));
                money(r, 8, vnd(withheld));
            }
            for (int i = 0; i < headers.length; i++) {
                sheet.autoSizeColumn(i);
            }
            workbook.write(out);
            return out.toByteArray();
        } catch (IOException e) {
            throw new AppException("PAYROLL_EXPORT_FAILED",
                    "Xuất tờ khai thất bại, vui lòng thử lại", HttpStatus.INTERNAL_SERVER_ERROR);
        }
    }

    // ---- Tính toán ----

    // Lương tháng (mặc định): giữ nguyên công thức 9 bước theo lương cơ bản
    void payByMonth(Payroll payroll, Rules rules, BigDecimal[] att, BigDecimal paidDays) {
        // Lương chính = lương cơ bản / ngày công chuẩn × (công thường + công lễ nghỉ hưởng lương)
        payroll.setAttendanceSalary(vnd(payroll.getBaseSalary()
                .multiply(paidDays)
                .divide(rules.workdaysDivisor(), 10, RoundingMode.HALF_UP)));
        // Tăng ca = lương cơ bản / ngày công chuẩn động / 8 × giờ tăng ca × hệ số
        payroll.setOtAmount(vnd(payroll.getBaseSalary()
                .divide(rules.workdaysDivisor(), 10, RoundingMode.HALF_UP)
                .divide(BigDecimal.valueOf(8), 10, RoundingMode.HALF_UP)
                .multiply(att[1])
                .multiply(rules.otMultiplier())));
        // Lương lễ = lương ngày × công lễ đi làm × hệ số + lương giờ × giờ OT lễ × hệ số (BLLĐ Đ98)
        BigDecimal dayRate = payroll.getBaseSalary()
                .divide(rules.workdaysDivisor(), 10, RoundingMode.HALF_UP);
        payroll.setHolidayAmount(vnd(dayRate.multiply(att[2]).multiply(rules.holidayMultiplier())
                .add(dayRate.divide(BigDecimal.valueOf(8), 10, RoundingMode.HALF_UP)
                        .multiply(att[3]).multiply(rules.holidayMultiplier()))));
        // Lương cuối tuần = lương ngày × công CN × hệ số + lương giờ × giờ OT CN × hệ số
        payroll.setWeekendAmount(vnd(dayRate.multiply(att[4]).multiply(rules.weekendMultiplier())
                .add(dayRate.divide(BigDecimal.valueOf(8), 10, RoundingMode.HALF_UP)
                        .multiply(att[5]).multiply(rules.weekendMultiplier()))));
        // Phụ trội đêm = lương giờ × (giờ đêm × 30% + giờ OT đêm × 20%) (BLLĐ Đ98)
        BigDecimal hourRate = payroll.getBaseSalary()
                .divide(rules.workdaysDivisor(), 10, RoundingMode.HALF_UP)
                .divide(BigDecimal.valueOf(8), 10, RoundingMode.HALF_UP);
        payroll.setNightAmount(vnd(hourRate.multiply(
                att[6].multiply(rules.nightMultiplier()).add(att[7].multiply(rules.nightOtExtra())))));
    }

    // Lương giờ/ngày: đơn giá × giờ/công thực tế, giờ công = công × 8 + OT.
    // Hệ số 1.5/3/2 áp trên toàn bộ tiền giờ tương ứng (BLLĐ Đ98).
    // Chưa có đơn giá thì tạm tính 0 (cảnh báo do settle() phát ra để bảng nào cũng thấy)
    void payByRate(Payroll payroll, Employee employee, PayBasis payBasis, Rules rules,
            BigDecimal[] att, BigDecimal paidDays) {
        if (employee.getPayRate() == null) {
            payroll.setAttendanceSalary(BigDecimal.ZERO);
            payroll.setOtAmount(BigDecimal.ZERO);
            payroll.setHolidayAmount(BigDecimal.ZERO);
            payroll.setWeekendAmount(BigDecimal.ZERO);
            return;
        }
        BigDecimal rate = employee.getPayRate();
        BigDecimal hourRate = payBasis == PayBasis.HOURLY
                ? rate
                : rate.divide(rules.hoursPerDay(), 10, RoundingMode.HALF_UP);
        BigDecimal dayRate = payBasis == PayBasis.DAILY
                ? rate
                : rate.multiply(rules.hoursPerDay());
        payroll.setAttendanceSalary(vnd(dayRate.multiply(paidDays)));
        payroll.setOtAmount(vnd(hourRate.multiply(att[1]).multiply(rules.otMultiplier())));
        payroll.setHolidayAmount(vnd(hourRate
                .multiply(att[2].multiply(rules.hoursPerDay()).add(att[3]))
                .multiply(rules.holidayMultiplier())));
        payroll.setWeekendAmount(vnd(hourRate
                .multiply(att[4].multiply(rules.hoursPerDay()).add(att[5]))
                .multiply(rules.weekendMultiplier())));
        payroll.setNightAmount(vnd(hourRate.multiply(
                att[6].multiply(rules.nightMultiplier()).add(att[7].multiply(rules.nightOtExtra())))));
    }

    // Lương sản phẩm/khoán: lương chính = tổng tiền sản phẩm trong kỳ
    // cộng lương lễ nghỉ (bình quân ngày × ngày lễ nghỉ)
    void payByPiece(Payroll payroll, ProductionRecordRepository.PieceTotalRow piece, long holidaysOff,
            BigDecimal[] att, Rules rules) {
        BigDecimal total = piece == null ? BigDecimal.ZERO : orZero(piece.getPieceTotal());
        long days = piece == null || piece.getPieceDays() == null ? 0 : piece.getPieceDays();
        BigDecimal avgDaily = days == 0 ? BigDecimal.ZERO
                : total.divide(BigDecimal.valueOf(days), 10, RoundingMode.HALF_UP);
        payroll.setAttendanceSalary(vnd(total.add(avgDaily.multiply(BigDecimal.valueOf(holidaysOff)))));
        payroll.setOtAmount(BigDecimal.ZERO);
        payroll.setHolidayAmount(BigDecimal.ZERO);
        payroll.setWeekendAmount(BigDecimal.ZERO);
        // Phụ trội đêm quy theo giờ bình quân (bình quân ngày ÷ 8)
        BigDecimal avgHourly = days == 0 ? BigDecimal.ZERO
                : avgDaily.divide(BigDecimal.valueOf(8), 10, RoundingMode.HALF_UP);
        payroll.setNightAmount(vnd(avgHourly.multiply(
                att[6].multiply(rules.nightMultiplier()).add(att[7].multiply(rules.nightOtExtra())))));
    }

    // Lương khoán = mức khoán × % hoàn thành trong kỳ (Đ90 BLLĐ).
    // % mặc định 100, quản lý sửa tay qua PUT khi nghiệm thu thấp hơn.
    void payByContract(Payroll payroll, Employee employee, Rules rules) {
        if (employee.getPayRate() == null) {
            payroll.setAttendanceSalary(BigDecimal.ZERO);
            payroll.setOtAmount(BigDecimal.ZERO);
            payroll.setHolidayAmount(BigDecimal.ZERO);
            payroll.setWeekendAmount(BigDecimal.ZERO);
            payroll.setNightAmount(BigDecimal.ZERO);
            return;
        }
        BigDecimal completion = payroll.getContractCompletion();
        if (completion == null) {
            // Dòng cũ chưa có % nghiệm thu thì mặc định 100; 0% nghiệm thu là hợp lệ
            // (không đạt) và phải giữ nguyên để không trả lương khoán oan
            completion = BigDecimal.valueOf(100);
            payroll.setContractCompletion(completion);
        }
        payroll.setAttendanceSalary(vnd(employee.getPayRate()
                .multiply(completion)
                .divide(BigDecimal.valueOf(100), 10, RoundingMode.HALF_UP)));
        payroll.setOtAmount(BigDecimal.ZERO);
        payroll.setHolidayAmount(BigDecimal.ZERO);
        payroll.setWeekendAmount(BigDecimal.ZERO);
        payroll.setNightAmount(BigDecimal.ZERO);
    }

    // Lương doanh thu = lương cứng theo công + hoa hồng trên phần vượt chỉ tiêu.
    // Chưa có tỉ lệ hoa hồng thì lương cứng vẫn tính, hoa hồng 0 (cảnh báo ở settle).
    void payByRevenue(Payroll payroll, Employee employee, BigDecimal revenueTotal,
            Rules rules, BigDecimal paidDays) {
        BigDecimal hard = payroll.getBaseSalary()
                .multiply(paidDays)
                .divide(rules.workdaysDivisor(), 10, RoundingMode.HALF_UP);
        BigDecimal commission = BigDecimal.ZERO;
        if (employee.getCommissionRate() != null) {
            BigDecimal target = orZero(employee.getRevenueTarget());
            BigDecimal excess = orZero(revenueTotal).subtract(target);
            if (excess.signum() > 0) {
                commission = excess.multiply(employee.getCommissionRate())
                        .divide(BigDecimal.valueOf(100), 10, RoundingMode.HALF_UP);
            }
        }
        payroll.setAttendanceSalary(vnd(hard.add(commission)));
        payroll.setOtAmount(BigDecimal.ZERO);
        payroll.setHolidayAmount(BigDecimal.ZERO);
        payroll.setWeekendAmount(BigDecimal.ZERO);
        payroll.setNightAmount(BigDecimal.ZERO);
    }

    BigDecimal advanceTotalOf(Long employeeId, String period) {
        return advanceRepository.sumAdvancesByPeriod(period).stream()
                .filter(r -> employeeId.equals(r.getEmployeeId()))
                .map(r -> orZero(r.getAdvanceTotal()))
                .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    BigDecimal bonusTotalOf(Long employeeId, String period) {
        return bonusRepository.sumBonusesByPeriod(period).stream()
                .filter(r -> employeeId.equals(r.getEmployeeId()))
                .map(r -> orZero(r.getBonusTotal()))
                .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    BigDecimal kpiTotalOf(Long employeeId, String period) {
        return kpiRecordRepository.sumKpiByPeriod(period).stream()
                .filter(r -> employeeId.equals(r.getEmployeeId()))
                .map(r -> orZero(r.getKpiTotal()))
                .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    // Tổng khoản tùy chỉnh [0] + trong đó phần đóng BH [1] của 1 người trong kỳ
    BigDecimal[] customTotalsOf(Long employeeId, String period) {
        BigDecimal total = BigDecimal.ZERO;
        BigDecimal insurable = BigDecimal.ZERO;
        for (PayrollCustomItemRepository.CustomTotalRow r
                : customItemRepository.sumCustomByPeriod(period)) {
            if (employeeId.equals(r.getEmployeeId())) {
                total = total.add(orZero(r.getCustomTotal()));
                insurable = insurable.add(orZero(r.getInsurableTotal()));
            }
        }
        return new BigDecimal[]{total, insurable};
    }

    // Lương ngừng việc (Đ99 BLLĐ) theo ngày ngừng rơi vào ngày làm việc:
    // 14 ngày đầu trả 100% lương hợp đồng, từ ngày 15 trả không thấp hơn tối thiểu
    // vùng (phần thỏa thuận cao hơn đơn vị cộng tay qua PUT).
    // Dùng lương tháng đã quy đổi (lương hệ số quy ra tháng) chứ không phải lương
    // ghi trên hồ sơ — với lương hệ số, lương hồ sơ chỉ là căn cứ đóng BH.
    BigDecimal stoppagePay(BigDecimal baseSalary, Region region, Rules rules, long stoppageDays) {
        if (stoppageDays <= 0) {
            return BigDecimal.ZERO;
        }
        BigDecimal base = orZero(baseSalary);
        BigDecimal dayRate = base.divide(rules.workdaysDivisor(), 10, RoundingMode.HALF_UP);
        BigDecimal minDay = minWageOf(rules, region)
                .divide(rules.workdaysDivisor(), 10, RoundingMode.HALF_UP);
        long full = Math.min(stoppageDays, 14);
        long rest = Math.max(0, stoppageDays - 14);
        return vnd(dayRate.multiply(BigDecimal.valueOf(full))
                .add(minDay.multiply(BigDecimal.valueOf(rest))));
    }

    // Chốt bảo hiểm + thuế + thực nhận từ các thành phần lương.
    // Dùng chung cho tính mới và tính lại sau khi sửa tay.
    // Giữ chữ ký cũ cho các lời gọi không có số giờ OT (miễn toàn bộ OT như trước)
    void settle(Payroll payroll, Employee employee, Rules rules, long unpaidDays, List<String> warnings) {
        settle(payroll, employee, rules, unpaidDays, warnings, null);
    }

    void settle(Payroll payroll, Employee employee, Rules rules, long unpaidDays,
            List<String> warnings, BigDecimal totalOtHours) {
        BigDecimal base = orZero(payroll.getBaseSalary());
        if (base.signum() == 0) {
            warnings.add("Lương cơ bản chưa được thiết lập");
        }
        PayBasis payBasis = employee.getPayBasis() == null ? PayBasis.MONTHLY : employee.getPayBasis();
        if (ContractType.PROBATION.equals(employee.getContractType())
                && employee.getOfficialSalary() != null
                && orZero(payroll.getBaseSalary()).multiply(BigDecimal.valueOf(100))
                        .compareTo(employee.getOfficialSalary().multiply(BigDecimal.valueOf(85))) < 0) {
            warnings.add("Lương thử việc thấp hơn 85% lương chính thức, kiểm tra lại");
        }
        if ((payBasis == PayBasis.HOURLY || payBasis == PayBasis.DAILY) && employee.getPayRate() == null) {
            warnings.add("Chưa thiết lập đơn giá theo %s nên lương chính tạm tính bằng 0"
                    .formatted(payBasis == PayBasis.HOURLY ? "giờ" : "ngày"));
        }
        if (payBasis == PayBasis.PIECE) {
            warnings.add("Lương sản phẩm chưa tính phụ trội làm thêm/lễ đi làm — cộng tay nếu phát sinh");
        }
        if (payBasis == PayBasis.CONTRACT && employee.getPayRate() == null) {
            warnings.add("Chưa thiết lập mức khoán nên lương khoán tạm tính bằng 0");
        }
        if (payBasis == PayBasis.COEFFICIENT
                && (employee.getSalaryCoefficient() == null
                        || employee.getSalaryCoefficient().signum() <= 0)) {
            warnings.add("Chưa thiết lập hệ số lương nên lương hệ số tạm tính bằng 0");
        }
        if (payBasis == PayBasis.REVENUE) {
            if (employee.getCommissionRate() == null) {
                warnings.add("Chưa thiết lập tỉ lệ hoa hồng nên chỉ tính lương cứng theo công");
            } else if (employee.getRevenueTarget() == null
                    || employee.getRevenueTarget().signum() <= 0) {
                // Chỉ tiêu 0/null thì mọi đồng doanh số đều thành "vượt" — 99% là quên
                // đặt chỉ tiêu chứ không phải khoán 100% doanh số
                warnings.add("Chưa đặt chỉ tiêu doanh thu nên hoa hồng đang tính trên toàn bộ doanh số");
            }
        }
        // Không có thu nhập nào trong kỳ mà phụ cấp cũng bằng 0 (tháng vắng toàn
        // phần): cảnh báo ở đây để bảng/chi tiết (tính thử lại) đều thấy; số 0 do
        // calculate() đặt, sửa tay đặt 0 cũng báo, sửa tay số khác thì giữ
        boolean noEarning = orZero(payroll.getAttendanceSalary())
                .add(orZero(payroll.getOtAmount()))
                .add(orZero(payroll.getHolidayAmount()))
                .add(orZero(payroll.getWeekendAmount()))
                .add(orZero(payroll.getNightAmount()))
                .add(orZero(payroll.getStoppageAmount()))
                .add(orZero(payroll.getBonusAmount()))
                .add(orZero(payroll.getKpiAmount()))
                .add(orZero(payroll.getCustomAmount()))
                .add(orZero(payroll.getAllowance())).signum() == 0;
        if (noEarning) {
            warnings.add("Không có thu nhập trong kỳ nên phụ cấp tạm tính bằng 0");
        }
        if (ContractType.PROBATION.equals(employee.getContractType())
                && employee.getStartDate() != null && employee.getEndDate() != null) {
            long days = java.time.temporal.ChronoUnit.DAYS.between(
                    employee.getStartDate(), employee.getEndDate()) + 1;
            int max = EmployeeService.maxProbationDays(
                    employee.getEducationLevel(), Boolean.TRUE.equals(employee.getManager()));
            if (days > max) {
                warnings.add("Thời gian thử việc %d ngày vượt tối đa %d ngày theo trình độ, kiểm tra lại"
                        .formatted(days, max));
            }
        }
        BigDecimal gross = grossOf(payroll);

        BigDecimal insurance;
        BigDecimal bhtnPaid = BigDecimal.ZERO;
        if (employee.getInsuranceNo() == null || employee.getInsuranceNo().isBlank()) {
            insurance = BigDecimal.ZERO;
            payroll.setEmployerInsurance(BigDecimal.ZERO);
            warnings.add("Chưa có thông tin bảo hiểm nên không trừ bảo hiểm");
        } else if (unpaidDays > 14) {
            insurance = BigDecimal.ZERO;
            payroll.setEmployerInsurance(BigDecimal.ZERO);
            warnings.add("Nghỉ không lương quá 14 ngày nên tháng này không đóng bảo hiểm");
        } else {
            // BHXH + BHYT trần 20 lần lương cơ sở; BHTN trần riêng 20 lần lương tối
            // thiểu vùng nơi nhân viên làm việc. Căn cứ đóng gồm lương hợp đồng cộng
            // phụ cấp phải đóng: mức chung công ty (nặng nhọc, thâm niên, khu vực...)
            // và mức riêng từng người ghi trong HĐLĐ (QĐ 595)
            if (base.compareTo(minWageOf(rules, employee.getRegion())) < 0) {
                warnings.add("Lương đóng bảo hiểm thấp hơn lương tối thiểu vùng, kiểm tra lại");
            }
            BigDecimal insurableBase = base.add(orZero(rules.insurableAllowances()))
                    .add(orZero(employee.getInsurableAllowance()))
                    .add(orZero(payroll.getCustomInsurable()));
            BigDecimal socialBase = insurableBase.min(rules.insuranceCap());
            BigDecimal social = socialBase.multiply(rules.bhxhRate().add(rules.bhytRate()))
                    .divide(BigDecimal.valueOf(100), 10, RoundingMode.HALF_UP);
            BigDecimal unemployment;
            if (ContractType.PROBATION.equals(employee.getContractType())) {
                unemployment = BigDecimal.ZERO;
                warnings.add("Hợp đồng thử việc nên không đóng bảo hiểm thất nghiệp");
            } else if (isShortContract(employee)) {
                // HĐ xác định thời hạn dưới 3 tháng: chưa thuộc đối tượng BHTN (Đ43 Luật Việc làm)
                unemployment = BigDecimal.ZERO;
                warnings.add("Hợp đồng dưới 3 tháng nên không đóng bảo hiểm thất nghiệp");
            } else {
                BigDecimal bhtnBase = insurableBase.min(bhtnCapOf(rules, employee.getRegion()));
                unemployment = bhtnBase.multiply(rules.bhtnRate())
                        .divide(BigDecimal.valueOf(100), 10, RoundingMode.HALF_UP);
            }
            insurance = social.add(unemployment);
            bhtnPaid = unemployment;
            // Phần người sử dụng lao động đóng (trích chi phí, theo dõi 338):
            // (BHXH hưu trí + ốm đau + BHYT + TNLĐ-BNN) trên cùng căn cứ trần 20 lần
            // lương cơ sở; BHTN_ER trên trần 20 lần tối thiểu vùng (trừ diện không đóng BHTN)
            BigDecimal socialEr = socialBase
                    .multiply(rules.bhxhErRate().add(rules.bhxhOsErRate())
                            .add(rules.bhytErRate()).add(rules.tnldErRate()))
                    .divide(BigDecimal.valueOf(100), 10, RoundingMode.HALF_UP);
            BigDecimal unemploymentEr = unemployment.signum() == 0 ? BigDecimal.ZERO
                    : insurableBase.min(bhtnCapOf(rules, employee.getRegion()))
                            .multiply(rules.bhtnErRate())
                            .divide(BigDecimal.valueOf(100), 10, RoundingMode.HALF_UP);
            payroll.setEmployerInsurance(vnd(socialEr.add(unemploymentEr)));
        }

        int dependents = employee.getDependents() == null ? 0 : employee.getDependents();
        BigDecimal deduction = rules.selfDeduction()
                .add(rules.dependentDeduction().multiply(BigDecimal.valueOf(dependents)));
        // Tiền làm thêm giờ + làm lễ/CN trong mức luật được miễn thuế (NĐ 253 Đ26).
        // Vượt trần giờ/tháng thì phần tiền tương ứng với giờ vượt phải chịu thuế:
        // miễn theo tỉ lệ giờ trong trần trên tổng giờ.
        // Miễn thuế OT/lễ/CN/đêm theo Luật TNCN 2025 Đ4 K8: cư trú áp dụng từ kỳ
        // tính thuế 2026; không cư trú chỉ từ 01/07/2026 (trước đó tính trên toàn bộ)
        boolean otExempt = isOtExemptApplicable(employee, payroll.getPeriod());
        BigDecimal exemptOt = otExempt ? allowedOtExemption(payroll, rules, totalOtHours)
                : BigDecimal.ZERO;
        BigDecimal nightExempt = otExempt ? orZero(payroll.getNightAmount()) : BigDecimal.ZERO;
        if (totalOtHours != null && totalOtHours.compareTo(rules.otMonthCap()) > 0
                && orZero(payroll.getOtAmount()).add(orZero(payroll.getHolidayAmount()))
                        .add(orZero(payroll.getWeekendAmount())).signum() > 0) {
            warnings.add("Tổng giờ làm thêm vượt %s giờ/tháng, phần tiền vượt trần đã tính chịu thuế TNCN"
                    .formatted(rules.otMonthCap().toPlainString()));
        }
        BigDecimal taxable = gross.subtract(insurance).subtract(deduction).subtract(exemptOt)
                .subtract(lunchExempt(payroll, rules))
                .subtract(nightExempt);

        BigDecimal pit;
        if (Boolean.FALSE.equals(employee.getResident())) {
            // Không cư trú: 20% trên thu nhập sau trừ các khoản miễn (từ 07/2026 gồm
            // cả OT/đêm; trước đó trên toàn bộ), không giảm trừ gia cảnh
            BigDecimal nonResidentBase = otExempt
                    ? gross.subtract(exemptOt).subtract(nightExempt)
                            .subtract(lunchExempt(payroll, rules)).max(BigDecimal.ZERO)
                    : gross;
            pit = nonResidentBase.multiply(rules.nonResidentRate())
                    .divide(BigDecimal.valueOf(100), 10, RoundingMode.HALF_UP);
            warnings.add("Cá nhân không cư trú nên thuế tính 20% trên toàn bộ thu nhập");
        } else if (isShortContract(employee)) {
            // Vãng lai (không HĐ/HĐ dưới 3 tháng): từ ngưỡng/lần thì khấu trừ 10% trên tổng thu nhập
            if (gross.compareTo(rules.vangLaiThreshold()) >= 0) {
                pit = gross.multiply(rules.vangLaiRate())
                        .divide(BigDecimal.valueOf(100), 10, RoundingMode.HALF_UP);
                warnings.add("Hợp đồng dưới 3 tháng nên khấu trừ thuế vãng lai %s%% trên tổng thu nhập"
                        .formatted(rules.vangLaiRate().toPlainString()));
            } else {
                pit = BigDecimal.ZERO;
                warnings.add("Hợp đồng dưới 3 tháng nhưng thu nhập dưới ngưỡng khấu trừ vãng lai nên chưa trừ thuế");
            }
        } else if (employee.getPersonalTaxCode() == null || employee.getPersonalTaxCode().isBlank()) {
            pit = BigDecimal.ZERO;
            warnings.add("Chưa có mã số thuế cá nhân nên không tính được thuế thu nhập cá nhân");
        } else {
            pit = progressivePit(taxable.max(BigDecimal.ZERO), rules.pitBrackets());
        }

        payroll.setInsuranceDeduction(vnd(insurance));
        payroll.setBhtnAmount(vnd(bhtnPaid));
        BigDecimal advance = orZero(payroll.getAdvanceAmount());
        if (advance.signum() > 0 && advance.compareTo(gross) > 0) {
            warnings.add("Tạm ứng vượt tổng thu nhập, kiểm tra lại khoản ứng");
        }
        payroll.setNetSalary(vnd(gross.subtract(insurance).subtract(pit)
                .subtract(orZero(payroll.getOtherDeduction()))
                .subtract(advance)));
    }

    // Tính lại trên bản sao để lấy cảnh báo khi xem (không lưu DB)
    void settleDryRun(Payroll payroll, Employee employee, Rules rules, long unpaidDays,
            List<String> warnings, BigDecimal totalOtHours) {
        Payroll copy = new Payroll();
        copy.setPeriod(payroll.getPeriod());
        copy.setBaseSalary(payroll.getBaseSalary());
        copy.setAttendanceSalary(payroll.getAttendanceSalary());
        copy.setOtAmount(payroll.getOtAmount());
        copy.setHolidayAmount(payroll.getHolidayAmount());
        copy.setWeekendAmount(payroll.getWeekendAmount());
        copy.setNightAmount(payroll.getNightAmount());
        copy.setStoppageAmount(payroll.getStoppageAmount());
        copy.setBonusAmount(payroll.getBonusAmount());
        copy.setKpiAmount(payroll.getKpiAmount());
        copy.setCustomAmount(payroll.getCustomAmount());
        copy.setCustomInsurable(payroll.getCustomInsurable());
        copy.setAdvanceAmount(payroll.getAdvanceAmount());
        copy.setContractCompletion(payroll.getContractCompletion());
        copy.setAllowance(payroll.getAllowance());
        copy.setOtherDeduction(payroll.getOtherDeduction());
        settle(copy, employee, rules, unpaidDays, warnings, totalOtHours);
    }

    // Miễn thuế OT/đêm theo Luật TNCN 2025 Đ4 K8: cư trú từ kỳ tính thuế 2026,
    // không cư trú từ 01/07/2026 (kỳ yyyy-MM >= 2026-07)
    boolean isOtExemptApplicable(Employee employee, String period) {
        if (employee == null || !Boolean.FALSE.equals(employee.getResident())) {
            return true;
        }
        if (period == null) {
            return false;
        }
        try {
            return YearMonth.parse(period.trim()).compareTo(YearMonth.of(2026, 7)) >= 0;
        } catch (java.time.format.DateTimeParseException e) {
            return false;
        }
    }

    // HĐ ngắn hạn (vãng lai): thử việc luôn ngắn hạn (tối đa 60 ngày);
    // HĐ xác định thời hạn thì xét thời hạn ghi trên HĐ dưới 3 tháng
    boolean isShortContract(Employee employee) {
        if (employee == null || employee.getContractType() == null) {
            return false;
        }
        if (ContractType.PROBATION.equals(employee.getContractType())) {
            return true;
        }
        if (ContractType.FIXED_TERM.equals(employee.getContractType())
                && employee.getStartDate() != null && employee.getEndDate() != null) {
            return employee.getEndDate().isBefore(employee.getStartDate().plusMonths(3));
        }
        return false;
    }

    // Phần tiền ăn giữa ca được miễn thuế: tối đa bằng tiền ăn trong phụ cấp,
    // không quá trần luật (730k trước 07/2026, 1.2tr từ 07/2026 — NĐ 253 Đ8)
    BigDecimal lunchExempt(Payroll payroll, Rules rules) {
        return rules.lunchAllowance().min(rules.lunchExemptCap()).min(orZero(payroll.getAllowance()));
    }

    // Phần tiền OT/lễ/CN được miễn thuế: toàn bộ khi trong trần giờ/tháng,
    // vượt trần thì miễn theo tỉ lệ giờ trong trần trên tổng giờ OT
    BigDecimal allowedOtExemption(Payroll payroll, Rules rules, BigDecimal totalOtHours) {
        BigDecimal exemptTotal = orZero(payroll.getOtAmount()).add(orZero(payroll.getHolidayAmount()))
                .add(orZero(payroll.getWeekendAmount()));
        if (totalOtHours == null || totalOtHours.signum() <= 0
                || totalOtHours.compareTo(rules.otMonthCap()) <= 0) {
            return exemptTotal;
        }
        return exemptTotal.multiply(rules.otMonthCap())
                .divide(totalOtHours, 10, RoundingMode.HALF_UP);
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
        // Ngày nghỉ hằng tuần do doanh nghiệp chọn (1–7 ISO, mặc định 7 = Chủ nhật — Đ111)
        int restValue = ruleValueOrDefault(byType, "CALC", "WEEKLY_REST_DAY", BigDecimal.valueOf(7))
                .intValue();
        DayOfWeek weeklyRest = (restValue >= 1 && restValue <= 7)
                ? DayOfWeek.of(restValue) : DayOfWeek.SUNDAY;
        // Ngày công chuẩn động của kỳ = số ngày trong tháng trừ ngày nghỉ hằng tuần.
        // Dòng WORKDAYS cũ (26 cố định) còn giá trị lịch sử, không đọc nữa.
        YearMonth ym = YearMonth.from(at);
        long restCount = ym.atDay(1).datesUntil(ym.atEndOfMonth().plusDays(1))
                .filter(d -> d.getDayOfWeek() == weeklyRest).count();
        BigDecimal workdays = BigDecimal.valueOf(ym.lengthOfMonth() - restCount);
        BigDecimal otMult = ruleValue(byType, "OT", "OT_MULTIPLIER");
        // DB cũ chưa seed thì mặc định hệ số lễ 300% theo BLLĐ Đ98
        BigDecimal holidayMult = ruleValueOrDefault(byType, "OT", "HOLIDAY_MULTIPLIER", new BigDecimal("3"));
        // DB cũ chưa seed thì mặc định hệ số cuối tuần 200% theo BLLĐ Đ98
        BigDecimal weekendMult = ruleValueOrDefault(byType, "OT", "WEEKEND_MULTIPLIER", new BigDecimal("2"));
        // Phụ trội làm đêm +30%, OT đêm thêm +20% (BLLĐ Đ98)
        BigDecimal nightMult = ruleValueOrDefault(byType, "OT", "NIGHT_MULTIPLIER", new BigDecimal("0.3"));
        BigDecimal nightOtExtra = ruleValueOrDefault(byType, "OT", "NIGHT_OT_EXTRA", new BigDecimal("0.2"));
        BigDecimal bhxh = ruleValue(byType, "INSURANCE", "BHXH");
        BigDecimal bhyt = ruleValue(byType, "INSURANCE", "BHYT");
        BigDecimal bhtn = ruleValue(byType, "INSURANCE", "BHTN");
        // Trần giờ làm thêm BLLĐ Đ107 (DB cũ chưa seed thì mặc định 40 giờ/tháng, 200 giờ/năm)
        BigDecimal otMonthCap = ruleValueOrDefault(byType, "CALC", "OT_MONTH_CAP", new BigDecimal("40"));
        BigDecimal otYearCap = ruleValueOrDefault(byType, "CALC", "OT_YEAR_CAP", new BigDecimal("200"));
        // Ngưỡng vãng lai 2tr/lần trước 2026, 5tr/lần từ 2026 (NĐ 253); thuế suất khấu trừ 10%
        BigDecimal vangLaiThreshold = ruleValueOrDefault(byType, "CALC", "VANG_LAI_THRESHOLD",
                at.isBefore(LocalDate.of(2026, 1, 1)) ? new BigDecimal("2000000") : new BigDecimal("5000000"));
        BigDecimal vangLaiRate = ruleValueOrDefault(byType, "CALC", "VANG_LAI_RATE", new BigDecimal("10"));
        // Cá nhân không cư trú: 20% toàn phần, không giảm trừ
        BigDecimal nonResidentRate = ruleValueOrDefault(byType, "CALC", "NON_RESIDENT_RATE", new BigDecimal("20"));
        // Ngày công chuẩn quy ra giờ (DB cũ chưa seed thì mặc định 8 giờ/ngày)
        BigDecimal hoursPerDay = ruleValueOrDefault(byType, "CALC", "HOURS_PER_DAY", new BigDecimal("8"));
        // Lương tối thiểu giờ từng vùng (NĐ 293/2025 từ 2026; DB cũ chưa seed thì dùng mặc định)
        Map<String, BigDecimal> minWageHours = new HashMap<>();
        minWageHours.put(Region.VUNG_I.name(),
                ruleValueOrDefault(byType, "CALC", "MIN_WAGE_HOUR_VUNG_I", new BigDecimal("25500")));
        minWageHours.put(Region.VUNG_II.name(),
                ruleValueOrDefault(byType, "CALC", "MIN_WAGE_HOUR_VUNG_II", new BigDecimal("22700")));
        minWageHours.put(Region.VUNG_III.name(),
                ruleValueOrDefault(byType, "CALC", "MIN_WAGE_HOUR_VUNG_III", new BigDecimal("20000")));
        minWageHours.put(Region.VUNG_IV.name(),
                ruleValueOrDefault(byType, "CALC", "MIN_WAGE_HOUR_VUNG_IV", new BigDecimal("17800")));
        BigDecimal insCap = ruleValue(byType, "CALC", "INSURANCE_CAP");
        // Lương tối thiểu từng vùng (NĐ 293/2025 từ 2026; DB cũ chưa seed thì dùng mặc định)
        Map<String, BigDecimal> minWages = new HashMap<>();
        minWages.put(Region.VUNG_I.name(),
                ruleValueOrDefault(byType, "CALC", "MIN_WAGE_VUNG_I", new BigDecimal("5310000")));
        minWages.put(Region.VUNG_II.name(),
                ruleValueOrDefault(byType, "CALC", "MIN_WAGE_VUNG_II", new BigDecimal("4730000")));
        minWages.put(Region.VUNG_III.name(),
                ruleValueOrDefault(byType, "CALC", "MIN_WAGE_VUNG_III", new BigDecimal("4140000")));
        minWages.put(Region.VUNG_IV.name(),
                ruleValueOrDefault(byType, "CALC", "MIN_WAGE_VUNG_IV", new BigDecimal("3700000")));
        BigDecimal self = ruleValue(byType, "DEDUCTION", "SELF");
        BigDecimal dependent = ruleValue(byType, "DEDUCTION", "DEPENDENT");
        BigDecimal allowance = byType.getOrDefault("ALLOWANCE", List.of()).stream()
                .filter(r -> !"LUNCH_EXEMPT_CAP".equals(r.getRuleKey()))
                .map(SalaryRule::getRuleValue)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        // Tiền ăn giữa ca trong phụ cấp + trần miễn thuế (730k trước 07/2026, 1.2tr từ 07/2026 — NĐ 253 Đ8)
        BigDecimal lunchAllowance = byType.getOrDefault("ALLOWANCE", List.of()).stream()
                .filter(r -> "LUNCH".equals(r.getRuleKey()))
                .map(SalaryRule::getRuleValue)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        BigDecimal lunchExemptCap = ruleValueOrDefault(byType, "ALLOWANCE", "LUNCH_EXEMPT_CAP",
                at.isBefore(LocalDate.of(2026, 7, 1)) ? new BigDecimal("730000") : new BigDecimal("1200000"));
        List<PitBracket> brackets = byType.getOrDefault("PIT_BRACKET", List.of()).stream()
                .map(r -> new PitBracket(new BigDecimal(r.getRuleKey()), r.getRuleValue()))
                .sorted(Comparator.comparing(PitBracket::upperBound))
                .toList();
        if (brackets.isEmpty()) {
            throw new AppException("SALARY_RULE_MISSING",
                    "Thiếu biểu thuế TNCN, liên hệ quản trị viên", HttpStatus.INTERNAL_SERVER_ERROR);
        }
        // Trần OT năm ngành đặc thù (300 giờ thay vì 200)
        BigDecimal otYearCapSpecial = ruleValueOrDefault(byType, "CALC", "OT_YEAR_CAP_SPECIAL",
                new BigDecimal("300"));
        // Phụ cấp phải đóng BHXH (nặng nhọc, thâm niên, khu vực...) cộng vào căn cứ đóng
        BigDecimal insurable = byType.getOrDefault("ALLOWANCE_INSURABLE", List.of()).stream()
                .map(SalaryRule::getRuleValue)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        // Kỳ hạn trả lương: ngày trả của tháng sau (mặc định mùng 5) + lãi chậm %/năm
        int paymentDay = ruleValueOrDefault(byType, "CALC", "PAYMENT_DAY", new BigDecimal("5"))
                .intValue();
        BigDecimal lateRate = ruleValueOrDefault(byType, "CALC", "LATE_ANNUAL_RATE", new BigDecimal("4"));
        // Lương cơ sở nhà nước (2,34tr trước 07/2026, 2,53tr từ 07/2026 — mốc lương hệ số)
        BigDecimal stateBase = ruleValueOrDefault(byType, "CALC", "STATE_BASE_SALARY",
                at.isBefore(LocalDate.of(2026, 7, 1)) ? new BigDecimal("2340000") : new BigDecimal("2530000"));
        // Đơn giá 1 điểm KPI (mặc định 0 = chưa áp dụng)
        BigDecimal kpiUnit = ruleValueOrDefault(byType, "CALC", "KPI_UNIT", BigDecimal.ZERO);
        // BHXH hưu trí-tử tuất 14% + ốm đau-thai sản 3% + BHYT 3% + TNLĐ-BNN 0,5%
        // (mặc định theo Luật BHXH 2024; TNLĐ 0,3% nếu đủ điều kiện NĐ 58 — chỉnh rule)
        BigDecimal bhxhEr = ruleValueOrDefault(byType, "INSURANCE", "BHXH_ER", new BigDecimal("14"));
        BigDecimal bhxhOsEr = ruleValueOrDefault(byType, "INSURANCE", "BHXH_OS_ER", new BigDecimal("3"));
        BigDecimal bhytEr = ruleValueOrDefault(byType, "INSURANCE", "BHYT_ER", new BigDecimal("3"));
        BigDecimal tnldEr = ruleValueOrDefault(byType, "INSURANCE", "TNLD_ER", new BigDecimal("0.5"));
        BigDecimal bhtnEr = ruleValueOrDefault(byType, "INSURANCE", "BHTN_ER", new BigDecimal("1"));
        return new Rules(workdays, otMult, holidayMult, weekendMult, nightMult, nightOtExtra, otMonthCap, otYearCap,
                hoursPerDay, vangLaiThreshold, vangLaiRate, nonResidentRate, bhxh, bhyt, bhtn, insCap, minWages, minWageHours, allowance, lunchAllowance, lunchExemptCap, self, dependent, brackets,
                weeklyRest, otYearCapSpecial, insurable,
                Math.min(Math.max(paymentDay, 1), 28), lateRate,
                stateBase, kpiUnit, bhxhEr, bhxhOsEr, bhytEr, tnldEr, bhtnEr);
    }

    // Lương tối thiểu vùng làm việc của nhân viên (thiếu thì lấy vùng I)
    BigDecimal minWageOf(Rules rules, Region region) {
        Region r = region == null ? Region.VUNG_I : region;
        return rules.minWages().getOrDefault(r.name(), rules.minWages().get(Region.VUNG_I.name()));
    }

    // Trần BHTN = 20 lần lương tối thiểu vùng nơi nhân viên làm việc
    BigDecimal bhtnCapOf(Rules rules, Region region) {
        return minWageOf(rules, region).multiply(BigDecimal.valueOf(20));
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

    // Công thường đã trừ công ngày nghỉ tuần (tính hệ số cuối tuần riêng).
    // att = [công thường, OT thường, công lễ, OT lễ, công cuối tuần, OT cuối tuần].
    // NV chỉ làm ngày nghỉ tuần vẫn có dòng vì sumMonthly gộp mọi dòng trong kỳ.
    Map<Long, BigDecimal[]> attendanceMap(LocalDate firstDay, LocalDate lastDay, DayOfWeek restDay) {
        Set<LocalDate> holidayDates = publicHolidayRepository.findByHolidayDateBetween(firstDay, lastDay).stream()
                .map(PublicHoliday::getHolidayDate)
                .collect(Collectors.toSet());
        List<LocalDate> restDates = new ArrayList<>();
        for (LocalDate day = firstDay; !day.isAfter(lastDay); day = day.plusDays(1)) {
            if (day.getDayOfWeek() == restDay && !holidayDates.contains(day)) {
                restDates.add(day);
            }
        }
        Map<Long, BigDecimal[]> weekend = new HashMap<>();
        if (!restDates.isEmpty()) {
            for (AttendanceRepository.WeekendRow row : attendanceRepository.sumWeekend(restDates)) {
                weekend.put(row.getEmployeeId(),
                        new BigDecimal[]{orZero(row.getWeekendDays()), orZero(row.getWeekendOtHours())});
            }
        }
        Map<Long, BigDecimal[]> map = new HashMap<>();
        for (AttendanceRepository.MonthlyAttendanceRow row
                : attendanceRepository.sumMonthly(firstDay, lastDay)) {
            BigDecimal[] wen = weekend.getOrDefault(row.getEmployeeId(),
                    new BigDecimal[]{BigDecimal.ZERO, BigDecimal.ZERO});
            map.put(row.getEmployeeId(),
                    new BigDecimal[]{orZero(row.getWorkDays()).subtract(wen[0]),
                            orZero(row.getOtHours()).subtract(wen[1]),
                            orZero(row.getHolidayDays()), orZero(row.getHolidayOtHours()), wen[0], wen[1],
                            orZero(row.getNightHours()), orZero(row.getNightOtHours())});
        }
        return map;
    }

    // Ngày lễ trong kỳ (trừ Chủ nhật đã là ngày nghỉ hằng tuần),
    // ngày lễ từng người đi làm và từng ngày nghỉ không lương của mỗi người.
    // Nghỉ lễ hưởng nguyên lương trừ ngày trùng nghỉ không lương.
    record HolidayOffs(Set<LocalDate> holidays,
            Map<Long, Set<LocalDate>> worked,
            Map<Long, Set<LocalDate>> unpaid,
            DayOfWeek restDay) {
        long daysOff(Long employeeId) {
            Set<LocalDate> w = worked.getOrDefault(employeeId, Set.of());
            Set<LocalDate> u = unpaid.getOrDefault(employeeId, Set.of());
            return holidays.stream().filter(d -> !w.contains(d) && !u.contains(d)).count();
        }

        long unpaidDays(Long employeeId) {
            return unpaid.getOrDefault(employeeId, Set.of()).stream()
                    .filter(d -> d.getDayOfWeek() != restDay && !holidays.contains(d))
                    .count();
        }
    }

    HolidayOffs holidayOffs(LocalDate firstDay, LocalDate lastDay, DayOfWeek restDay) {
        Set<LocalDate> holidays = publicHolidayRepository.findByHolidayDateBetween(firstDay, lastDay).stream()
                .map(PublicHoliday::getHolidayDate)
                .filter(d -> d.getDayOfWeek() != restDay)
                .collect(Collectors.toSet());
        return new HolidayOffs(holidays, holidayWorkMap(firstDay, lastDay), unpaidDaySets(firstDay, lastDay),
                restDay);
    }

    // Ngày lễ từng người đi làm trong kỳ (để trừ khỏi công lễ hưởng lương)
    Map<Long, Set<LocalDate>> holidayWorkMap(LocalDate firstDay, LocalDate lastDay) {
        Map<Long, Set<LocalDate>> map = new HashMap<>();
        for (AttendanceRepository.HolidayWorkRow row : attendanceRepository.findHolidayWork(firstDay, lastDay)) {
            map.computeIfAbsent(row.getEmployeeId(), k -> new HashSet<>()).add(row.getWorkDate());
        }
        return map;
    }

    // Số ngày nghỉ không lương tính theo NGÀY LÀM VIỆC (trừ ngày nghỉ tuần và lễ),
    // đúng định nghĩa "14 ngày làm việc" của khoản 5 Điều 33 Luật BHXH 2024
    Map<Long, Long> unpaidDaysMap(LocalDate firstDay, LocalDate lastDay, DayOfWeek restDay) {
        Set<LocalDate> holidays = publicHolidayRepository.findByHolidayDateBetween(firstDay, lastDay).stream()
                .map(PublicHoliday::getHolidayDate)
                .collect(Collectors.toSet());
        Map<Long, Long> map = new HashMap<>();
        for (Map.Entry<Long, Set<LocalDate>> entry : unpaidDaySets(firstDay, lastDay).entrySet()) {
            long working = entry.getValue().stream()
                    .filter(d -> d.getDayOfWeek() != restDay && !holidays.contains(d))
                    .count();
            map.put(entry.getKey(), working);
        }
        return map;
    }

    // Từng ngày nghỉ không lương trong kỳ của mỗi người: đơn đã duyệt các loại
    // UNPAID/SICK/MATERNITY (nghỉ hưởng chế độ từ 14 ngày làm việc cũng không đóng BH)
    // cộng ngày LEAVE công 0 / ABSENT ghi trên bảng công (chưa có đơn thì vẫn là ngày không lương)
    Map<Long, Set<LocalDate>> unpaidDaySets(LocalDate firstDay, LocalDate lastDay) {
        Map<Long, Set<LocalDate>> map = new HashMap<>();
        for (LeaveType type : List.of(LeaveType.UNPAID, LeaveType.SICK, LeaveType.MATERNITY)) {
            addLeaveDays(map, leaveRequestRepository.findApprovedOverlapping(
                    LeaveStatus.APPROVED, type, firstDay, lastDay), firstDay, lastDay);
        }
        for (AttendanceRepository.UnpaidAttendanceRow row
                : attendanceRepository.findUnpaidAttendanceDays(firstDay, lastDay)) {
            map.computeIfAbsent(row.getEmployeeId(), k -> new HashSet<>()).add(row.getWorkDate());
        }
        return map;
    }

    private void addLeaveDays(Map<Long, Set<LocalDate>> map, List<LeaveRequest> leaves,
            LocalDate firstDay, LocalDate lastDay) {
        for (LeaveRequest leave : leaves) {
            if (leave.getEmployee() == null) {
                continue;
            }
            LocalDate from = leave.getStartDate().isAfter(firstDay) ? leave.getStartDate() : firstDay;
            LocalDate to = leave.getEndDate().isBefore(lastDay) ? leave.getEndDate() : lastDay;
            Set<LocalDate> days = map.computeIfAbsent(leave.getEmployee().getId(), k -> new HashSet<>());
            for (LocalDate day = from; !day.isAfter(to); day = day.plusDays(1)) {
                days.add(day);
            }
        }
    }

    long unpaidDaysOf(Long employeeId, LocalDate firstDay, LocalDate lastDay, DayOfWeek restDay) {
        return unpaidDaysMap(firstDay, lastDay, restDay).getOrDefault(employeeId, 0L);
    }

    // Ngày ngừng việc (Đ99) rơi vào ngày làm việc (trừ ngày nghỉ tuần và lễ)
    Map<Long, Long> stoppageDaysMap(LocalDate firstDay, LocalDate lastDay, DayOfWeek restDay) {
        Set<LocalDate> holidays = publicHolidayRepository.findByHolidayDateBetween(firstDay, lastDay).stream()
                .map(PublicHoliday::getHolidayDate)
                .collect(Collectors.toSet());
        Map<Long, Long> map = new HashMap<>();
        Map<Long, Set<LocalDate>> all = new HashMap<>();
        for (AttendanceRepository.UnpaidAttendanceRow row
                : attendanceRepository.findStoppageDays(firstDay, lastDay)) {
            all.computeIfAbsent(row.getEmployeeId(), k -> new HashSet<>()).add(row.getWorkDate());
        }
        for (Map.Entry<Long, Set<LocalDate>> entry : all.entrySet()) {
            long working = entry.getValue().stream()
                    .filter(d -> d.getDayOfWeek() != restDay && !holidays.contains(d))
                    .count();
            if (working > 0) {
                map.put(entry.getKey(), working);
            }
        }
        return map;
    }

    // ---- Trình bày ----

    PayrollTableResponse toTable(YearMonth month, List<Payroll> rows, Rules rules,
            boolean finalized, List<String> warnings) {
        List<PayrollRowResponse> items = new ArrayList<>();
        BigDecimal totalNet = BigDecimal.ZERO;
        DayOfWeek restDay = rules.weeklyRestDay();
        Map<Long, BigDecimal[]> attendance = attendanceMap(month.atDay(1), month.atEndOfMonth(), restDay);
        // tính 1 lần cho cả bảng, tránh query đơn nghỉ lặp lại theo từng NV
        Map<Long, Long> unpaidMap = finalized
                ? Map.of()
                : unpaidDaysMap(month.atDay(1), month.atEndOfMonth(), restDay);
        HolidayOffs offs = finalized
                ? null
                : holidayOffs(month.atDay(1), month.atEndOfMonth(), restDay);
        // giờ OT lũy kế từ đầu năm từng người — kiểm tra trần năm (BLLĐ Đ107:
        // 200 giờ, ngành đặc thù 300 giờ)
        Map<Long, BigDecimal> yearOtMap = new HashMap<>();
        // NV hưởng lương sản phẩm có sản lượng trong kỳ hay không
        Map<Long, ProductionRecordRepository.PieceTotalRow> pieceMap = new HashMap<>();
        // NV hưởng lương doanh thu có doanh số trong kỳ hay không
        Map<Long, BigDecimal> revenueMap = new HashMap<>();
        if (!finalized) {
            for (AttendanceRepository.YearOtRow row : attendanceRepository.sumOtYearToDate(
                    LocalDate.of(month.getYear(), 1, 1), month.atEndOfMonth())) {
                yearOtMap.put(row.getEmployeeId(), orZero(row.getYearOtHours()));
            }
            for (ProductionRecordRepository.PieceTotalRow row
                    : productionRecordRepository.sumPieceByPeriod(month.atDay(1), month.atEndOfMonth())) {
                pieceMap.put(row.getEmployeeId(), row);
            }
            for (RevenueRecordRepository.RevenueTotalRow row
                    : revenueRecordRepository.sumRevenueByPeriod(month.atDay(1), month.atEndOfMonth())) {
                revenueMap.put(row.getEmployeeId(), orZero(row.getRevenueTotal()));
            }
        }
        for (Payroll payroll : rows) {
            List<String> rowWarnings = new ArrayList<>();
            BigDecimal[] att = new BigDecimal[]{BigDecimal.ZERO, BigDecimal.ZERO, BigDecimal.ZERO,
                    BigDecimal.ZERO, BigDecimal.ZERO, BigDecimal.ZERO,
                    BigDecimal.ZERO, BigDecimal.ZERO};
            if (payroll.getEmployee() != null) {
                att = attendance.getOrDefault(payroll.getEmployee().getId(), att);
            }
            BigDecimal totalOtHours = att[1].add(att[3]).add(att[5]);
            // Dòng tạm ứng không BH/thuế nên bỏ qua tính thử (tránh cảnh báo oan
            // kiểu "lương cơ bản chưa thiết lập" do base 0)
            if (!finalized && payroll.getEmployee() != null
                    && !RunType.ADVANCE.equals(payroll.getRunType())) {
                long unpaid = unpaidMap.getOrDefault(payroll.getEmployee().getId(), 0L);
                settleDryRun(payroll, payroll.getEmployee(), rules, unpaid, rowWarnings, totalOtHours);
                long holidaysOff = offs.daysOff(payroll.getEmployee().getId());
                if (att[0].signum() == 0 && att[1].signum() == 0
                        && att[2].signum() == 0 && att[3].signum() == 0
                        && att[4].signum() == 0 && att[5].signum() == 0 && holidaysOff == 0) {
                    rowWarnings.add("Chưa có dữ liệu chấm công tháng này, tạm tính 0 công");
                }
                if (totalOtHours.compareTo(rules.otMonthCap()) > 0) {
                    rowWarnings.add("Tổng giờ làm thêm %s giờ vượt trần %s giờ/tháng, phần tiền vượt đã tính chịu thuế TNCN"
                            .formatted(totalOtHours.toPlainString(), rules.otMonthCap().toPlainString()));
                }
                BigDecimal yearOt = yearOtMap.getOrDefault(payroll.getEmployee().getId(), BigDecimal.ZERO);
                BigDecimal yearCap = Boolean.TRUE.equals(payroll.getEmployee().getSpecialOt())
                        ? rules.otYearCapSpecial() : rules.otYearCap();
                if (yearOt.compareTo(yearCap) > 0) {
                    rowWarnings.add("Tổng giờ làm thêm từ đầu năm %s giờ vượt trần %s giờ/năm, rà soát lại phân công"
                            .formatted(yearOt.toPlainString(), yearCap.toPlainString()));
                }
                PayBasis basis = payroll.getEmployee().getPayBasis() == null
                        ? PayBasis.MONTHLY : payroll.getEmployee().getPayBasis();
                if (basis == PayBasis.PIECE && !pieceMap.containsKey(payroll.getEmployee().getId())) {
                    rowWarnings.add("Chưa có sản lượng trong kỳ nên lương sản phẩm tạm tính bằng 0");
                }
                if (basis == PayBasis.REVENUE && !revenueMap.containsKey(payroll.getEmployee().getId())) {
                    rowWarnings.add("Chưa có doanh số trong kỳ nên chỉ tính lương cứng theo công");
                }
                if (basis == PayBasis.CONTRACT && payroll.getEmployee().getPayRate() == null) {
                    rowWarnings.add("Chưa thiết lập mức khoán nên lương khoán tạm tính bằng 0");
                }
            }
            items.add(toRow(payroll, rules, rowWarnings, att[0], att[1], att[2], att[4], totalOtHours));
            totalNet = totalNet.add(orZero(payroll.getNetSalary()));
        }
        List<String> allWarnings = new ArrayList<>(warnings);
        if (!finalized) {
            // Cả năm chưa khai báo ngày lễ nào thì 99% là quên seed (không có API
            // quản lý lễ) — không cảnh báo từng tháng vì hầu hết các tháng vốn
            // không có lễ
            LocalDate yearStart = LocalDate.of(month.getYear(), 1, 1);
            if (publicHolidayRepository
                    .findByHolidayDateBetween(yearStart, yearStart.withDayOfYear(
                            yearStart.isLeapYear() ? 366 : 365))
                    .isEmpty()) {
                allWarnings.add("Năm %d chưa khai báo ngày lễ nào, kiểm tra lại lịch nghỉ lễ"
                        .formatted(month.getYear()));
            }
            for (PayrollRowResponse item : items) {
                for (String warning : item.warnings()) {
                    allWarnings.add(item.employeeCode() + " (" + item.fullName() + "): " + warning);
                }
            }
        }
        return new PayrollTableResponse(month, finalized, items.size(), vnd(totalNet), allWarnings, items);
    }

    PayrollRowResponse toRow(Payroll payroll, Rules rules, List<String> warnings,
            BigDecimal workDays, BigDecimal otHours, BigDecimal holidayDays, BigDecimal weekendDays,
            BigDecimal totalOtHours) {
        Employee employee = payroll.getEmployee();
        int dependents = employee == null || employee.getDependents() == null
                ? 0 : employee.getDependents();
        BigDecimal gross = grossOf(payroll);
        // Lượt tạm ứng không tính BH/thuế nên thu nhập chịu thuế hiển thị bằng 0
        // Diện vãng lai khấu trừ phẳng 10% trên tổng thu nhập; không cư trú trước
        // 07/2026 tính trên toàn bộ, từ 07/2026 trừ các khoản miễn như cư trú
        BigDecimal taxable;
        if (RunType.ADVANCE.equals(payroll.getRunType())) {
            taxable = BigDecimal.ZERO;
        } else if (employee != null && Boolean.FALSE.equals(employee.getResident())
                && !isOtExemptApplicable(employee, payroll.getPeriod())) {
            taxable = gross;
        } else if (isShortContract(employee)
                && (employee == null || !Boolean.FALSE.equals(employee.getResident()))) {
            taxable = gross;
        } else {
            taxable = gross.subtract(orZero(payroll.getInsuranceDeduction()))
                    .subtract(rules.selfDeduction())
                    .subtract(rules.dependentDeduction().multiply(BigDecimal.valueOf(dependents)))
                    .subtract(allowedOtExemption(payroll, rules, totalOtHours))
                    .subtract(lunchExempt(payroll, rules))
                    .subtract(orZero(payroll.getNightAmount()));
        }
        BigDecimal pit = gross.subtract(orZero(payroll.getInsuranceDeduction()))
                .subtract(orZero(payroll.getOtherDeduction()))
                .subtract(orZero(payroll.getAdvanceAmount()))
                .subtract(orZero(payroll.getNetSalary()));
        return new PayrollRowResponse(
                payroll.getId(),
                employee == null ? null : employee.getId(),
                employee == null ? null : employee.getCode(),
                employee == null ? null : employee.getFullName(),
                employee == null ? null : employee.getDepartment(),
                orZero(payroll.getBaseSalary()),
                vnd(workDays),
                vnd(otHours),
                vnd(holidayDays),
                vnd(weekendDays),
                orZero(payroll.getAttendanceSalary()),
                orZero(payroll.getOtAmount()),
                orZero(payroll.getHolidayAmount()),
                orZero(payroll.getWeekendAmount()),
                orZero(payroll.getNightAmount()),
                orZero(payroll.getStoppageAmount()),
                orZero(payroll.getBonusAmount()),
                orZero(payroll.getKpiAmount()),
                orZero(payroll.getCustomAmount()),
                orZero(payroll.getAdvanceAmount()),
                orZero(payroll.getAllowance()),
                vnd(gross),
                orZero(payroll.getInsuranceDeduction()),
                orZero(payroll.getEmployerInsurance()),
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
            throw new AppException("PERIOD_NOT_CLOSED",
                    "Chỉ tính lương cho tháng đã qua, tháng hiện tại và tương lai chưa tính được",
                    HttpStatus.BAD_REQUEST);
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

    // Tổng thu nhập = lương chính + OT/lễ/CN/đêm + ngừng việc + thưởng + KPI
    // + khoản tùy chỉnh + phụ cấp. Mọi nơi (settle/toRow/tờ khai/hạch toán)
    // đều dùng chung để không lệch số.
    BigDecimal grossOf(Payroll payroll) {
        return orZero(payroll.getAttendanceSalary())
                .add(orZero(payroll.getOtAmount()))
                .add(orZero(payroll.getHolidayAmount()))
                .add(orZero(payroll.getWeekendAmount()))
                .add(orZero(payroll.getNightAmount()))
                .add(orZero(payroll.getStoppageAmount()))
                .add(orZero(payroll.getBonusAmount()))
                .add(orZero(payroll.getKpiAmount()))
                .add(orZero(payroll.getCustomAmount()))
                .add(orZero(payroll.getAllowance()));
    }

    BigDecimal vnd(BigDecimal value) {
        return orZero(value).setScale(0, RoundingMode.HALF_UP);
    }
}
