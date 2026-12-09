package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.time.DayOfWeek;
import java.time.LocalDate;
import java.time.YearMonth;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.function.Function;
import java.util.stream.Collectors;

import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.config.BusinessClockConfig;
import com.smallbizmanager.backend.dto.request.AttendanceHolidayRequest;
import com.smallbizmanager.backend.dto.request.AttendanceSaveRequest;
import com.smallbizmanager.backend.dto.request.AttendanceStandardDaysRequest;
import com.smallbizmanager.backend.dto.request.AttendanceUpsertItem;
import com.smallbizmanager.backend.dto.request.AttendanceWeeklyRestRequest;
import com.smallbizmanager.backend.dto.response.AttendanceCellResponse;
import com.smallbizmanager.backend.dto.response.AttendanceHolidayResponse;
import com.smallbizmanager.backend.dto.response.AttendanceRowResponse;
import com.smallbizmanager.backend.dto.response.AttendanceTableResponse;
import com.smallbizmanager.backend.entity.Attendance;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.enums.AttendanceStatus;
import com.smallbizmanager.backend.enums.DayType;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.AttendanceRepository;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.util.MonthUtil;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// UC17 rút gọn: bảng công tháng + nhập tay.
// Mỗi ngày 1 dòng (công 0-1, giờ OT, trạng thái); loại OT suy từ ngày khi tính
// lương (ngày nghỉ hằng tuần x2 theo Điều 55 NĐ 145/2020, lễ x3, còn lại x1.5)
// nên không cần cột riêng.
// Công nhập vào ngày nghỉ hằng tuần là làm thêm nên khi hiển thị được quy đổi
// 8 giờ/công vào tổng OT, không cộng lẫn vào tổng công ngày thường.
// Lịch nghỉ/lễ và ngày công chuẩn do AttendanceCalendarService quản lý; nhập
// Excel/CSV do AttendanceImportService quản lý.
// Khóa công suy từ bảng lương: tháng đã có lương APPROVED/PAID thì không sửa.
@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class AttendanceService {

    AttendanceRepository attendanceRepository;
    EmployeeRepository employeeRepository;
    PayrollLockChecker payrollLockChecker;
    AttendanceCalendarService attendanceCalendarService;

    // trần làm thêm giờ/tháng/người (khoản 2 Điều 107 BLLĐ 2019) — chỉ cảnh báo, không chặn
    static final BigDecimal OT_MONTHLY_LIMIT = new BigDecimal("40");

    // trần làm thêm giờ/ngày (khoản 1 Điều 60 NĐ 145/2020): ngày thường không quá 4 giờ.
    // Ngày nghỉ hằng tuần/lễ luật cho tối đa 12 giờ nhưng hệ thống chặn mềm ở 8 giờ (1 ca)
    static final BigDecimal OT_DAILY_LIMIT = new BigDecimal("4");
    static final BigDecimal OT_NON_WORKING_DAY_LIMIT = new BigDecimal("8");

    // 1 ngày công chuẩn = 8 giờ; dùng để quy đổi công nhập vào ngày nghỉ hằng tuần thành giờ tăng ca
    static final BigDecimal REST_DAY_HOURS_PER_DAY = new BigDecimal("8");

    // lấy bảng công của tháng, kèm tổng công/OT/nghỉ; không truyền tháng thì lấy tháng hiện tại.
    // Không readOnly vì có tự bổ sung dòng ngày công chuẩn + bản ghi công ngày lễ.
    @Transactional
    public AttendanceTableResponse getTable(String month) {
        YearMonth ym = month == null || month.isBlank() ? YearMonth.now(BusinessClockConfig.ZONE) : MonthUtil.parseMonth(month);
        return buildTable(ym);
    }

    // lưu chấm công nhập tay
    @Transactional
    public AttendanceTableResponse saveManual(AttendanceSaveRequest request) {
        YearMonth ym = MonthUtil.parseMonth(request.month());
        if (request.items() == null || request.items().isEmpty()) {
            throw new AppException("EMPTY_ITEMS", "Danh sách chấm công không được để trống", HttpStatus.BAD_REQUEST);
        }
        Map<String, Employee> employees = employeesByCode(request.items());
        // validate toàn bộ input trước rồi mới kiểm tra khóa lương,
        // tránh tháng khóa + dòng sai lại trả nhầm PAYROLL_LOCKED
        List<ResolvedItem> items = request.items().stream()
                .map(item -> resolveItem(item, ym, employees))
                .toList();
        requireEditable(ym);
        try {
            saveAll(items, ym);
            attendanceRepository.flush();
        } catch (DataIntegrityViolationException e) {
            // 2 request cùng sửa 1 (NV, ngày): unique (employee_id, work_date) chặn ở DB
            throw new AppException("DUPLICATE_ATTENDANCE",
                    "Chấm công vừa bị thay đổi bởi thao tác khác, vui lòng tải lại bảng",
                    HttpStatus.CONFLICT);
        }
        return buildTable(ym);
    }

    // ngày công chuẩn: mặc định tự tính theo ngày nghỉ hằng tuần, người dùng vẫn
    // sửa tay được; gửi null để bỏ sửa tay và tính lại. Tháng khóa lương thì không sửa.
    @Transactional
    public AttendanceTableResponse updateStandardDays(AttendanceStandardDaysRequest request) {
        attendanceCalendarService.updateStandardDays(request);
        return buildTable(MonthUtil.parseMonth(request.month()));
    }

    // cấu hình thứ nghỉ hằng tuần cố định của công ty (Điều 111 BLLĐ 2019).
    // Áp dụng cho các tháng chưa có dòng ngày công chuẩn; tháng đã lưu giữ nguyên
    // (muốn tính lại thì gửi standardDays = null).
    @Transactional
    public AttendanceTableResponse updateWeeklyRest(AttendanceWeeklyRestRequest request, String month) {
        attendanceCalendarService.updateWeeklyRest(request);
        YearMonth ym = month == null || month.isBlank() ? YearMonth.now(BusinessClockConfig.ZONE) : MonthUtil.parseMonth(month);
        return buildTable(ym);
    }

    // tick ngày lễ/Tết của tháng (Điều 112 BLLĐ 2019). Ngày lễ nghỉ vẫn hưởng
    // nguyên lương nên mọi NV đang làm được cộng 1 công, không bị tính vắng.
    // Gửi danh sách mới: ngày không còn trong danh sách là bỏ tick.
    @Transactional
    public AttendanceTableResponse updateHolidays(AttendanceHolidayRequest request) {
        attendanceCalendarService.updateHolidays(request);
        return buildTable(MonthUtil.parseMonth(request.month()));
    }

    // gợi ý ngày lễ của tháng (dương lịch + Tết/Giỗ Tổ âm lịch) để FE tick nhanh
    @Transactional(readOnly = true)
    public List<AttendanceHolidayResponse> suggestHolidays(String month) {
        YearMonth ym = month == null || month.isBlank() ? YearMonth.now(BusinessClockConfig.ZONE) : MonthUtil.parseMonth(month);
        return attendanceCalendarService.suggestHolidays(ym);
    }

    private AttendanceTableResponse buildTable(YearMonth ym) {
        String period = ym.toString();
        LocalDate start = ym.atDay(1);
        LocalDate end = ym.atEndOfMonth();
        boolean locked = payrollLockChecker.isLocked(period);
        AttendanceCalendarService.MonthCalendar calendar = attendanceCalendarService.monthCalendar(ym);
        Set<DayOfWeek> weeklyRest = calendar.weeklyRestDays();
        Map<LocalDate, String> holidays = calendar.holidays().stream()
                .collect(Collectors.toMap(AttendanceHolidayResponse::date, AttendanceHolidayResponse::name));
        List<Employee> employees = employeeRepository.findByIsDeletedFalseOrderByCodeAsc();
        Map<String, Attendance> records = attendanceRepository.findByWorkDateBetween(start, end).stream()
                .collect(Collectors.toMap(
                        a -> a.getEmployee().getId() + "|" + a.getWorkDate(),
                        Function.identity(),
                        (a, b) -> a));
        if (!locked) {
            // lưu mẫu số để bảng lương đọc được (không ghi đè giá trị người dùng đã sửa tay)
            attendanceCalendarService.ensureMonthRow(ym, calendar.standardDays());
            // ngày lễ vẫn hưởng lương: tự bổ sung 1 công cho NV đang làm, kể cả NV mới vào sau
            attendanceCalendarService.syncHolidayRecords(calendar, employees, records);
        }
        List<AttendanceRowResponse> rows = new ArrayList<>();
        List<String> warnings = new ArrayList<>();
        LocalDate today = LocalDate.now(BusinessClockConfig.ZONE);
        for (Employee emp : employees) {
            List<AttendanceCellResponse> cells = new ArrayList<>();
            // contract với UC19 (PayrollService): totalWork/totalOt là tổng theo ô nhập để hiển thị;
            // lương tính theo trạng thái — ngày LEAVE cộng nguyên 1 công, ABSENT 0, còn lại theo ô nhập.
            // Công ngày nghỉ hằng tuần đã gộp vào totalOt (8 giờ/công) nhưng lương vẫn tính theo
            // ngày nghỉ (x2) — UC19 phải suy loại OT từ ngày của bản ghi như ghi chú đầu class.
            BigDecimal totalWork = BigDecimal.ZERO;
            BigDecimal totalOt = BigDecimal.ZERO;
            BigDecimal convertedRestWork = BigDecimal.ZERO;
            long leaveDays = 0;
            long absentDays = 0;
            for (int d = 1; d <= ym.lengthOfMonth(); d++) {
                LocalDate date = ym.atDay(d);
                DayType dayType = dayTypeOf(date, weeklyRest, holidays);
                // Ngày tương lai chưa phát sinh chấm công: bỏ qua dữ liệu seed/nhập trước,
                // tránh hiển thị 1 công hoặc tính vắng cho ngày chưa tới.
                Attendance a = date.isAfter(today) ? null : records.get(emp.getId() + "|" + date);
                if (a == null) {
                    // ngày nghỉ tuần / ngày lễ / ngày tương lai không phải đi làm nên không tính vắng
                    if (dayType == DayType.NORMAL && !date.isAfter(today)) {
                        absentDays++;
                    }
                    cells.add(new AttendanceCellResponse(date, null, null, null,
                            null, null, 0, 0, dayType));
                } else {
                    BigDecimal work = orZero(a.getWorkAmount());
                    if (dayType == DayType.WEEKLY_REST && work.signum() > 0) {
                        // công nhập vào ngày nghỉ hằng tuần là làm thêm: 1 công = 8 giờ tăng ca
                        totalOt = totalOt.add(work.multiply(REST_DAY_HOURS_PER_DAY));
                        convertedRestWork = convertedRestWork.add(work);
                    } else {
                        totalWork = totalWork.add(work);
                    }
                    BigDecimal otHours = orZero(a.getOtHours());
                    totalOt = totalOt.add(otHours);
                    addDailyOtLimitWarning(warnings, emp, date, dayType, otHours);
                    if (a.getStatus() == AttendanceStatus.LEAVE) {
                        leaveDays++;
                    } else if (a.getStatus() == AttendanceStatus.ABSENT) {
                        absentDays++;
                    }
                    cells.add(new AttendanceCellResponse(date, a.getWorkAmount(), a.getOtHours(),
                            a.getStatus(), a.getCheckIn(), a.getCheckOut(),
                            a.getLateMinutes(), a.getEarlyLeaveMinutes(), dayType));
                }
            }
            // công trên ngày nghỉ đã quy đổi vào tăng ca: nói rõ để không tưởng là mất công
            if (convertedRestWork.signum() > 0) {
                warnings.add(
                        "NV %s (%s): %s công làm thêm ngày nghỉ hằng tuần đã quy đổi thành %s giờ tăng ca (1 công = 8 giờ)"
                                .formatted(emp.getCode(), emp.getFullName(),
                                        convertedRestWork.stripTrailingZeros().toPlainString(),
                                        convertedRestWork.multiply(REST_DAY_HOURS_PER_DAY).stripTrailingZeros()
                                                .toPlainString()));
            }
            // công mà nhiều hơn số ngày trong tháng thì báo
            if (totalWork.compareTo(BigDecimal.valueOf(ym.lengthOfMonth())) > 0) {
                warnings.add("NV %s (%s): Tổng công vượt quá số ngày trong tháng"
                        .formatted(emp.getCode(), emp.getFullName()));
            }
            // tăng ca quá trần 40 giờ/tháng/người thì cảnh báo (khoản 2 Điều 107 BLLĐ 2019)
            if (totalOt.compareTo(OT_MONTHLY_LIMIT) > 0) {
                warnings.add("NV %s (%s): Tổng tăng ca %s giờ vượt trần 40 giờ/tháng"
                        .formatted(emp.getCode(), emp.getFullName(),
                                totalOt.stripTrailingZeros().toPlainString()));
            }
            rows.add(new AttendanceRowResponse(emp.getId(), emp.getCode(), emp.getFullName(),
                    cells, totalWork, totalOt, leaveDays, absentDays));
        }
        return new AttendanceTableResponse(period, ym.lengthOfMonth(), locked, calendar.standardDays(),
                weeklyRest.stream().sorted().toList(), calendar.holidays(), rows, warnings);
    }

    // ngày lễ ưu tiên hơn nghỉ tuần: lễ trùng Chủ nhật vẫn hiển thị là ngày lễ,
    // nhưng không cộng thêm công (lương tháng đã bao gồm ngày nghỉ tuần)
    private DayType dayTypeOf(LocalDate date, Set<DayOfWeek> weeklyRest, Map<LocalDate, String> holidays) {
        if (holidays.containsKey(date)) {
            return DayType.HOLIDAY;
        }
        return weeklyRest.contains(date.getDayOfWeek()) ? DayType.WEEKLY_REST : DayType.NORMAL;
    }

    // tăng ca của một ngày vượt trần thì cảnh báo: ngày thường 4 giờ (khoản 1 Điều 60
    // NĐ 145/2020), ngày nghỉ hằng tuần/lễ 8 giờ (luật cho tối đa 12 giờ, chặn mềm ở
    // 8 giờ = 1 ca). Chỉ cảnh báo, không chặn — áp cho cả nhập tay lẫn import Excel/CSV.
    private void addDailyOtLimitWarning(List<String> warnings, Employee emp, LocalDate date,
            DayType dayType, BigDecimal otHours) {
        BigDecimal limit = dayType == DayType.NORMAL ? OT_DAILY_LIMIT : OT_NON_WORKING_DAY_LIMIT;
        if (otHours.compareTo(limit) <= 0) {
            return;
        }
        String dayLabel = switch (dayType) {
            case HOLIDAY -> "ngày lễ";
            case WEEKLY_REST -> "ngày nghỉ hằng tuần";
            default -> "ngày thường";
        };
        warnings.add("NV %s (%s): Ngày %s tăng ca %s giờ vượt trần %s (tối đa %s giờ/ngày)"
                .formatted(emp.getCode(), emp.getFullName(), date.getDayOfMonth(),
                        otHours.stripTrailingZeros().toPlainString(), dayLabel,
                        limit.stripTrailingZeros().toPlainString()));
    }

    // tháng đã có bảng lương duyệt/chốt thì khóa, không cho sửa công
    void requireEditable(YearMonth ym) {
        if (payrollLockChecker.isLocked(ym.toString())) {
            throw new AppException("PAYROLL_LOCKED",
                    "Tháng %s đã có bảng lương duyệt/chốt, không được sửa chấm công".formatted(ym),
                    HttpStatus.CONFLICT);
        }
    }

    // gom mã NV của cả lô rồi load 1 lần, tránh query từng dòng
    Map<String, Employee> employeesByCode(List<AttendanceUpsertItem> items) {
        List<String> codes = items.stream()
                .filter(Objects::nonNull)
                .map(AttendanceUpsertItem::employeeCode)
                .filter(code -> code != null && !code.isBlank())
                .map(String::trim)
                .distinct()
                .toList();
        if (codes.isEmpty()) {
            return Map.of();
        }
        return employeeRepository.findByCodeInAndIsDeletedFalse(codes).stream()
                .collect(Collectors.toMap(Employee::getCode, Function.identity(), (a, b) -> a));
    }

    record ResolvedItem(Employee employee, LocalDate workDate, BigDecimal workAmount,
            BigDecimal otHours, AttendanceStatus status, boolean statusProvided) {
    }

    ResolvedItem resolveItem(AttendanceUpsertItem item, YearMonth ym, Map<String, Employee> employeesByCode) {
        if (item == null || item.employeeCode() == null || item.employeeCode().isBlank()) {
            throw new AppException("EMPLOYEE_REQUIRED", "Mã nhân viên không được để trống", HttpStatus.BAD_REQUEST);
        }
        String code = item.employeeCode().trim();
        Employee employee = employeesByCode.get(code);
        if (employee == null) {
            throw new AppException("EMPLOYEE_NOT_FOUND",
                    "Mã nhân viên %s không tồn tại, yêu cầu thêm hồ sơ trước".formatted(code),
                    HttpStatus.NOT_FOUND);
        }
        if (item.workDate() == null) {
            throw new AppException("WORK_DATE_REQUIRED", "Ngày chấm công không được để trống", HttpStatus.BAD_REQUEST);
        }
        if (!YearMonth.from(item.workDate()).equals(ym)) {
            throw new AppException("DATE_OUT_OF_MONTH",
                    "Ngày %s không thuộc tháng %s".formatted(item.workDate(), ym), HttpStatus.BAD_REQUEST);
        }
        // ô số công trống trong file hiểu là 1 công ngày thường theo file mẫu (chủ đích, không phải thiếu dữ liệu)
        BigDecimal workAmount = item.workAmount() == null ? BigDecimal.ONE : item.workAmount();
        if (workAmount.compareTo(BigDecimal.ZERO) < 0 || workAmount.compareTo(BigDecimal.ONE) > 0) {
            throw new AppException("INVALID_WORK_AMOUNT",
                    "Số công phải nằm trong khoảng 0–1", HttpStatus.BAD_REQUEST);
        }
        BigDecimal otHours = item.otHours() == null ? BigDecimal.ZERO : item.otHours();
        if (otHours.compareTo(BigDecimal.ZERO) < 0) {
            throw new AppException("INVALID_OT_HOURS", "Số giờ tăng ca không hợp lệ", HttpStatus.BAD_REQUEST);
        }
        AttendanceStatus status = parseStatus(item.status());
        boolean statusProvided = item.status() != null && !item.status().isBlank();
        if (status == null) {
            status = workAmount.compareTo(BigDecimal.ZERO) == 0 ? AttendanceStatus.ABSENT : AttendanceStatus.PRESENT;
        }
        return new ResolvedItem(employee, item.workDate(), workAmount, otHours, status, statusProvided);
    }

    // lưu hàng loạt dòng đã validate. Ngày nghỉ hằng tuần / ngày lễ xử lý riêng để
    // không tính nhầm thành vắng hoặc thành công ngày thường:
    // - ô trống gửi lên (0 công, 0 OT, không kèm trạng thái) = xoá bản ghi chấm công
    // - chỉ có OT mà không nhập công = có làm thêm, giữ khỏi bị tính vắng
    void saveAll(List<ResolvedItem> items, YearMonth ym) {
        AttendanceCalendarService.MonthCalendar calendar = attendanceCalendarService.monthCalendar(ym);
        Set<DayOfWeek> weeklyRest = calendar.weeklyRestDays();
        Set<LocalDate> holidayDates = calendar.holidays().stream()
                .map(AttendanceHolidayResponse::date)
                .collect(Collectors.toSet());
        for (ResolvedItem item : items) {
            boolean nonWorkingDay = weeklyRest.contains(item.workDate().getDayOfWeek())
                    || holidayDates.contains(item.workDate());
            if (!nonWorkingDay) {
                upsert(item);
            } else if (item.workAmount().signum() == 0 && !item.statusProvided()) {
                if (item.otHours().signum() == 0) {
                    deleteIfExists(item);
                } else {
                    upsert(new ResolvedItem(item.employee(), item.workDate(), item.workAmount(),
                            item.otHours(), AttendanceStatus.PRESENT, false));
                }
            } else {
                upsert(item);
            }
        }
    }

    private void deleteIfExists(ResolvedItem item) {
        attendanceRepository.findByEmployeeIdAndWorkDate(item.employee().getId(), item.workDate())
                .ifPresent(attendanceRepository::delete);
    }

    void upsert(ResolvedItem r) {
        Attendance attendance = attendanceRepository
                .findByEmployeeIdAndWorkDate(r.employee().getId(), r.workDate())
                .orElseGet(() -> {
                    Attendance fresh = new Attendance();
                    fresh.setEmployee(r.employee());
                    fresh.setWorkDate(r.workDate());
                    return fresh;
                });
        attendance.setWorkAmount(r.workAmount());
        attendance.setOtHours(r.otHours());
        attendance.setStatus(r.status());
        attendanceRepository.save(attendance);
    }

    private AttendanceStatus parseStatus(String status) {
        if (status == null || status.isBlank()) {
            return null;
        }
        try {
            return AttendanceStatus.valueOf(status.trim().toUpperCase());
        } catch (IllegalArgumentException e) {
            throw new AppException("INVALID_STATUS",
                    "Trạng thái không hợp lệ (PRESENT/ABSENT/LEAVE/HOLIDAY)", HttpStatus.BAD_REQUEST);
        }
    }

    private BigDecimal orZero(BigDecimal value) {
        return value == null ? BigDecimal.ZERO : value;
    }
}
