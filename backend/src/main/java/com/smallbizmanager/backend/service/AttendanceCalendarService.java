package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.time.DayOfWeek;
import java.time.LocalDate;
import java.time.YearMonth;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import com.smallbizmanager.backend.config.BusinessClockConfig;
import com.smallbizmanager.backend.dto.request.AttendanceHolidayItem;
import com.smallbizmanager.backend.dto.request.AttendanceHolidayRequest;
import com.smallbizmanager.backend.dto.request.AttendanceStandardDaysRequest;
import com.smallbizmanager.backend.dto.request.AttendanceWeeklyRestRequest;
import com.smallbizmanager.backend.dto.response.AttendanceHolidayResponse;
import com.smallbizmanager.backend.entity.Attendance;
import com.smallbizmanager.backend.entity.AttendanceMonth;
import com.smallbizmanager.backend.entity.CompanyInfo;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.enums.AttendanceStatus;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.AttendanceMonthRepository;
import com.smallbizmanager.backend.repository.AttendanceRepository;
import com.smallbizmanager.backend.repository.CompanyInfoRepository;
import com.smallbizmanager.backend.util.MonthUtil;
import com.smallbizmanager.backend.util.VietnameseLunarCalendar;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// Lịch của bảng công tháng, bám luật VN đang hiệu lực:
// - nghỉ hằng tuần cố định cấu hình theo công ty (Điều 111 BLLĐ 2019)
// - ngày lễ/Tết tick theo tháng (Điều 112 BLLĐ 2019), lưu JSON trong
//   attendance_months để không thêm bảng riêng
// - lễ vẫn được tính 1 công hưởng nguyên lương cho mọi NV đang làm
// - ngày công chuẩn = số ngày trong tháng - số ngày nghỉ tuần (không trừ lễ
//   vì lễ đã tính công), người dùng vẫn sửa tay được
// Ngày lễ gợi ý bằng thuật toán lịch âm Việt Nam (múi giờ UTC+7); ngày nghỉ bù
// do Chính phủ công bố từng năm nên gợi ý chỉ là mặc định, người dùng xác
// nhận/chỉnh lại trước khi lưu.
@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class AttendanceCalendarService {

    AttendanceMonthRepository attendanceMonthRepository;
    AttendanceRepository attendanceRepository;
    CompanyInfoRepository companyInfoRepository;
    PayrollLockChecker payrollLockChecker;

    static final ObjectMapper JSON = new ObjectMapper()
            .registerModule(new JavaTimeModule())
            // lưu ngày dạng "2026-09-02" cho dễ đọc trong DB
            .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
    static final long COMPANY_INFO_ID = 1L;
    // chưa cấu hình thì mặc định nghỉ Chủ nhật (Điều 111 BLLĐ 2019)
    static final Set<DayOfWeek> DEFAULT_WEEKLY_REST = Set.of(DayOfWeek.SUNDAY);
    // Tết Nguyên đán 5 ngày (Điều 112 BLLĐ 2019), gợi ý từ 29/30 tháng Chạp
    static final int TET_HOLIDAY_DAYS = 5;

    // dữ liệu lịch cần để dựng bảng công của 1 tháng
    public record MonthCalendar(int standardDays, Set<DayOfWeek> weeklyRestDays,
            List<AttendanceHolidayResponse> holidays) {
    }

    // đọc lịch tháng: mẫu số đã lưu (sửa tay) hoặc tự tính theo ngày nghỉ tuần
    @Transactional(readOnly = true)
    public MonthCalendar monthCalendar(YearMonth ym) {
        AttendanceMonth month = attendanceMonthRepository.findById(ym.toString()).orElse(null);
        Set<DayOfWeek> weeklyRest = weeklyRestDays();
        int standardDays = month == null
                ? computedStandardDays(ym, weeklyRest)
                : month.getStandardDays();
        List<AttendanceHolidayResponse> holidays = month == null
                ? List.of()
                : parseHolidays(month.getHolidaysJson());
        return new MonthCalendar(standardDays, weeklyRest, holidays);
    }

    // giữ dòng attendance_months để bảng lương đọc mẫu số; không ghi đè giá trị
    // người dùng đã sửa tay (INSERT ... ON CONFLICT DO NOTHING)
    @Transactional
    public void ensureMonthRow(YearMonth ym, int standardDays) {
        attendanceMonthRepository.insertIfAbsent(ym.toString(), standardDays);
    }

    // ngày công chuẩn: gửi null để bỏ sửa tay và tính lại theo ngày nghỉ tuần
    @Transactional
    public void updateStandardDays(AttendanceStandardDaysRequest request) {
        YearMonth ym = MonthUtil.parseMonth(request.month());
        if (request.standardDays() != null
                && (request.standardDays() < 1 || request.standardDays() > 31)) {
            throw new AppException("INVALID_STANDARD_DAYS",
                    "Ngày công chuẩn phải từ 1 đến 31", HttpStatus.BAD_REQUEST);
        }
        requireEditable(ym);
        int standardDays = request.standardDays() == null
                ? computedStandardDays(ym, weeklyRestDays())
                : request.standardDays();
        AttendanceMonth month = attendanceMonthRepository.findById(ym.toString())
                .orElseGet(() -> newMonth(ym));
        month.setStandardDays(standardDays);
        attendanceMonthRepository.save(month);
    }

    // cấu hình thứ nghỉ hằng tuần cố định của công ty (Điều 111 BLLĐ 2019).
    // Áp dụng cho các tháng chưa có dòng ngày công chuẩn; tháng đã lưu giữ nguyên
    // (muốn tính lại thì gửi standardDays = null).
    @Transactional
    public void updateWeeklyRest(AttendanceWeeklyRestRequest request) {
        Set<DayOfWeek> days = request.weeklyRestDays() == null
                ? Set.of()
                : request.weeklyRestDays().stream()
                        .filter(Objects::nonNull)
                        .collect(Collectors.toCollection(LinkedHashSet::new));
        if (days.isEmpty()) {
            throw new AppException("INVALID_WEEKLY_REST",
                    "Vui lòng chọn ít nhất một ngày nghỉ hằng tuần", HttpStatus.BAD_REQUEST);
        }
        CompanyInfo company = companyInfoRepository.findById(COMPANY_INFO_ID)
                .orElseThrow(() -> new AppException("COMPANY_NOT_CONFIGURED",
                        "Chưa có hồ sơ công ty", HttpStatus.NOT_FOUND));
        company.setWeeklyRestDays(days.stream().sorted().map(Enum::name)
                .collect(Collectors.joining(",")));
        companyInfoRepository.save(company);
    }

    // tick ngày lễ/Tết của tháng (Điều 112 BLLĐ 2019). Ngày lễ nghỉ vẫn hưởng
    // nguyên lương nên mọi NV đang làm được cộng 1 công, không bị tính vắng.
    // Gửi danh sách mới: ngày không còn trong danh sách là bỏ tick.
    @Transactional
    public void updateHolidays(AttendanceHolidayRequest request) {
        YearMonth ym = MonthUtil.parseMonth(request.month());
        requireEditable(ym);
        Map<LocalDate, String> requested = new LinkedHashMap<>();
        if (request.holidays() != null) {
            for (AttendanceHolidayItem item : request.holidays()) {
                if (item == null || item.date() == null) {
                    throw new AppException("HOLIDAY_DATE_REQUIRED",
                            "Ngày lễ không được để trống", HttpStatus.BAD_REQUEST);
                }
                if (!YearMonth.from(item.date()).equals(ym)) {
                    throw new AppException("DATE_OUT_OF_MONTH",
                            "Ngày %s không thuộc tháng %s".formatted(item.date(), ym),
                            HttpStatus.BAD_REQUEST);
                }
                if (item.name() == null || item.name().isBlank()) {
                    throw new AppException("HOLIDAY_NAME_REQUIRED",
                            "Tên ngày lễ không được để trống", HttpStatus.BAD_REQUEST);
                }
                if (requested.putIfAbsent(item.date(), item.name().trim()) != null) {
                    throw new AppException("DUPLICATE_HOLIDAY",
                            "Ngày %s bị tick trùng".formatted(item.date()), HttpStatus.BAD_REQUEST);
                }
            }
        }
        AttendanceMonth month = attendanceMonthRepository.findById(ym.toString())
                .orElseGet(() -> newMonth(ym));
        List<AttendanceHolidayResponse> existing = parseHolidays(month.getHolidaysJson());
        Set<LocalDate> existingDates = existing.stream()
                .map(AttendanceHolidayResponse::date)
                .collect(Collectors.toSet());
        // bỏ tick: xóa các bản ghi công lễ còn nguyên (chưa ai sửa)
        for (LocalDate date : existingDates) {
            if (!requested.containsKey(date)) {
                removeUntouchedHolidayRecords(date);
            }
        }
        // lưu lịch lễ mới vào attendance_months (sort theo ngày cho dễ đọc)
        List<AttendanceHolidayResponse> saved = requested.entrySet().stream()
                .sorted(Map.Entry.comparingByKey())
                .map(entry -> new AttendanceHolidayResponse(entry.getKey(), entry.getValue()))
                .toList();
        month.setHolidaysJson(toHolidaysJson(saved));
        attendanceMonthRepository.save(month);
    }

    // Gợi ý ngày lễ hưởng lương của tháng theo Điều 112 BLLĐ 2019: các ngày
    // dương lịch cố định + Tết Nguyên đán 5 ngày + Giỗ Tổ 10/3 âm lịch.
    // Quốc khánh 2 ngày (2/9 + 1 ngày liền kề) và các ngày nghỉ bù do Chính phủ
    // công bố hằng năm nên gợi ý chỉ là mặc định, người dùng sửa lại nếu cần.
    // Âm lịch tính theo thuật toán Việt Nam (UTC+7), không dùng lịch Trung Quốc.
    public List<AttendanceHolidayResponse> suggestHolidays(YearMonth ym) {
        int year = ym.getYear();
        List<AttendanceHolidayResponse> suggestions = new ArrayList<>();
        addIfInMonth(suggestions, ym, LocalDate.of(year, 1, 1), "Tết Dương lịch");
        addIfInMonth(suggestions, ym, LocalDate.of(year, 4, 30), "Ngày Giải phóng miền Nam");
        addIfInMonth(suggestions, ym, LocalDate.of(year, 5, 1), "Ngày Quốc tế Lao động");
        addIfInMonth(suggestions, ym, LocalDate.of(year, 9, 2), "Quốc khánh");
        addIfInMonth(suggestions, ym, LocalDate.of(year, 9, 3),
                "Quốc khánh (ngày liền kề, sửa nếu Chính phủ chọn 1/9)");

        // Tết Nguyên đán: gợi ý 5 ngày gồm 29/30 tháng Chạp + mùng 1 đến mùng 4
        LocalDate tet = VietnameseLunarCalendar.toSolar(year, 1, 1);
        LocalDate first = tet.minusDays(1);
        for (int i = 0; i < TET_HOLIDAY_DAYS; i++) {
            String name = i == 0
                    ? "Tết Âm lịch (29/30 tháng Chạp)"
                    : "Tết Âm lịch (mùng %d)".formatted(i + 1);
            addIfInMonth(suggestions, ym, first.plusDays(i), name);
        }
        LocalDate gioTo = VietnameseLunarCalendar.toSolar(year, 3, 10);
        addIfInMonth(suggestions, ym, gioTo, "Giỗ Tổ Hùng Vương");

        suggestions.sort(Comparator.comparing(AttendanceHolidayResponse::date));
        return suggestions;
    }

    // ngày lễ vẫn được tính 1 công hưởng nguyên lương, không phụ thuộc NV có quẹt hay không.
    // Lễ trùng ngày nghỉ tuần thì không tạo công (lương tháng đã bao gồm ngày nghỉ tuần);
    // NV làm thật ngày lễ thì giữ nguyên dữ liệu công/OT của họ.
    public void syncHolidayRecords(MonthCalendar calendar, List<Employee> employees,
            Map<String, Attendance> records) {
        LocalDate today = LocalDate.now(BusinessClockConfig.ZONE);
        for (AttendanceHolidayResponse holiday : calendar.holidays()) {
            LocalDate date = holiday.date();
            // ngày lễ tương lai chưa hưởng công, chờ tới ngày mới tự sinh bản ghi
            if (date.isAfter(today)) {
                continue;
            }
            if (calendar.weeklyRestDays().contains(date.getDayOfWeek())) {
                continue;
            }
            for (Employee emp : employees) {
                if (!employedOn(emp, date)) {
                    continue;
                }
                String key = emp.getId() + "|" + date;
                Attendance existing = records.get(key);
                if (existing == null) {
                    Attendance fresh = new Attendance();
                    fresh.setEmployee(emp);
                    fresh.setWorkDate(date);
                    fresh.setWorkAmount(BigDecimal.ONE);
                    fresh.setStatus(AttendanceStatus.HOLIDAY);
                    attendanceRepository.save(fresh);
                    records.put(key, fresh);
                } else if (existing.getStatus() == AttendanceStatus.ABSENT
                        && orZero(existing.getOtHours()).compareTo(BigDecimal.ZERO) == 0
                        && existing.getCheckIn() == null) {
                    // trước đó bị đánh vắng, giờ tick lễ -> thành ngày công hưởng lương
                    existing.setStatus(AttendanceStatus.HOLIDAY);
                    existing.setWorkAmount(BigDecimal.ONE);
                    attendanceRepository.save(existing);
                }
            }
        }
    }

    // ngày công chuẩn tự tính: số ngày trong tháng - số ngày nghỉ hằng tuần.
    // Không trừ ngày lễ vì lễ vẫn được tính công hưởng nguyên lương (Điều 112 BLLĐ 2019).
    int computedStandardDays(YearMonth ym, Set<DayOfWeek> weeklyRest) {
        int workingDays = 0;
        for (int d = 1; d <= ym.lengthOfMonth(); d++) {
            if (!weeklyRest.contains(ym.atDay(d).getDayOfWeek())) {
                workingDays++;
            }
        }
        return workingDays;
    }

    // ngày làm việc theo lịch công ty: không phải ngày nghỉ hằng tuần (Điều 111 BLLĐ 2019)
    // và không phải ngày lễ đã tick (Điều 112). Dùng để trừ quỹ phép năm đúng luật
    // (Điều 113: ngày nghỉ hằng tuần, ngày lễ không tính vào ngày nghỉ hằng năm) và
    // đồng bộ chấm công theo đơn nghỉ đã duyệt.
    public boolean isWorkingDay(LocalDate date) {
        if (weeklyRestDays().contains(date.getDayOfWeek())) {
            return false;
        }
        return monthCalendar(YearMonth.from(date)).holidays().stream()
                .noneMatch(holiday -> date.equals(holiday.date()));
    }

    // số ngày làm việc trong khoảng [startDate, endDate] để trừ quỹ phép năm
    public long workingDaysBetween(LocalDate startDate, LocalDate endDate) {
        long days = 0;
        for (LocalDate date = startDate; !date.isAfter(endDate); date = date.plusDays(1)) {
            if (isWorkingDay(date)) {
                days++;
            }
        }
        return days;
    }

    // đọc cấu hình nghỉ hằng tuần; chưa cấu hình thì mặc định nghỉ Chủ nhật
    private Set<DayOfWeek> weeklyRestDays() {
        return companyInfoRepository.findById(COMPANY_INFO_ID)
                .map(CompanyInfo::getWeeklyRestDays)
                .map(this::parseWeeklyRest)
                .filter(days -> !days.isEmpty())
                .orElse(DEFAULT_WEEKLY_REST);
    }

    private Set<DayOfWeek> parseWeeklyRest(String raw) {
        Set<DayOfWeek> days = new LinkedHashSet<>();
        if (raw == null || raw.isBlank()) {
            return days;
        }
        for (String part : raw.split(",")) {
            try {
                days.add(DayOfWeek.valueOf(part.trim().toUpperCase()));
            } catch (IllegalArgumentException ignored) {
                // dữ liệu cũ/bẩn thì bỏ qua, không làm sập bảng công
            }
        }
        return days;
    }

    // lịch lễ lưu JSON trong attendance_months: [{ "date": "2026-09-02", "name": "Quốc khánh" }]
    private List<AttendanceHolidayResponse> parseHolidays(String json) {
        if (json == null || json.isBlank()) {
            return List.of();
        }
        try {
            List<AttendanceHolidayResponse> holidays = JSON.readValue(json,
                    new TypeReference<List<AttendanceHolidayResponse>>() {
                    });
            return holidays.stream()
                    .filter(h -> h != null && h.date() != null)
                    .sorted(Comparator.comparing(AttendanceHolidayResponse::date))
                    .toList();
        } catch (Exception e) {
            // dữ liệu hỏng thì coi như chưa tick lễ, không làm sập bảng công
            return List.of();
        }
    }

    private String toHolidaysJson(List<AttendanceHolidayResponse> holidays) {
        try {
            return JSON.writeValueAsString(holidays);
        } catch (Exception e) {
            throw new AppException("HOLIDAY_SAVE_FAILED",
                    "Không lưu được lịch ngày lễ", HttpStatus.INTERNAL_SERVER_ERROR);
        }
    }

    private AttendanceMonth newMonth(YearMonth ym) {
        AttendanceMonth fresh = new AttendanceMonth();
        fresh.setPeriod(ym.toString());
        fresh.setStandardDays(computedStandardDays(ym, weeklyRestDays()));
        return fresh;
    }

    // tháng đã có bảng lương duyệt/chốt thì khóa, không cho sửa lịch công
    private void requireEditable(YearMonth ym) {
        if (payrollLockChecker.isLocked(ym.toString())) {
            throw new AppException("PAYROLL_LOCKED",
                    "Tháng %s đã có bảng lương duyệt/chốt, không được sửa chấm công".formatted(ym),
                    HttpStatus.CONFLICT);
        }
    }

    // bỏ tick ngày lễ: chỉ xóa bản ghi công lễ còn nguyên do hệ thống tạo,
    // giữ lại bản ghi NV có đi làm/sửa tay để không mất dữ liệu
    private void removeUntouchedHolidayRecords(LocalDate date) {
        for (Attendance a : attendanceRepository.findByWorkDateBetween(date, date)) {
            if (a.getStatus() == AttendanceStatus.HOLIDAY
                    && orZero(a.getOtHours()).compareTo(BigDecimal.ZERO) == 0
                    && a.getCheckIn() == null && a.getCheckOut() == null
                    && a.getLateMinutes() == 0 && a.getEarlyLeaveMinutes() == 0) {
                attendanceRepository.delete(a);
            }
        }
    }

    private void addIfInMonth(List<AttendanceHolidayResponse> suggestions, YearMonth ym,
            LocalDate date, String name) {
        if (YearMonth.from(date).equals(ym)) {
            suggestions.add(new AttendanceHolidayResponse(date, name));
        }
    }

    private boolean employedOn(Employee emp, LocalDate date) {
        // NV vào làm sau ngày lễ hoặc đã nghỉ trước ngày lễ thì không có công lễ
        return (emp.getStartDate() == null || !date.isBefore(emp.getStartDate()))
                && (emp.getEndDate() == null || !date.isAfter(emp.getEndDate()));
    }

    private BigDecimal orZero(BigDecimal value) {
        return value == null ? BigDecimal.ZERO : value;
    }
}
