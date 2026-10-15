package com.smallbizmanager.backend.service;

import static com.smallbizmanager.backend.util.ImportFileUtil.cellDateTime;
import static com.smallbizmanager.backend.util.ImportFileUtil.cellString;
import static com.smallbizmanager.backend.util.ImportFileUtil.col;
import static com.smallbizmanager.backend.util.ImportFileUtil.emptyToNull;
import static com.smallbizmanager.backend.util.ImportFileUtil.parseDateTime;
import static com.smallbizmanager.backend.util.ImportFileUtil.parseDirection;
import static com.smallbizmanager.backend.util.ImportFileUtil.readExcel;
import static com.smallbizmanager.backend.util.ImportFileUtil.readText;

import java.io.InputStream;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.YearMonth;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.request.AttendanceUpsertItem;
import com.smallbizmanager.backend.dto.response.AttendanceImportErrorRow;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.entity.PublicHoliday;
import com.smallbizmanager.backend.entity.WorkShift;
import com.smallbizmanager.backend.enums.AttendanceStatus;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.PublicHolidayRepository;
import com.smallbizmanager.backend.repository.WorkShiftRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// Suy công/OT từ log quẹt thẻ thô (mã NV + giờ + IN/OUT) theo ca làm việc:
// vào lấy sớm nhất, ra lấy muộn nhất, trừ giờ nghỉ trưa,
// đủ giờ chuẩn = 1 công, đủ nửa ngày = 0.5, OT từ 30p làm tròn 0.5h,
// đi muộn quá grace chỉ ghi nhận
@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class AttendanceDeriveService {

    EmployeeRepository employeeRepository;
    WorkShiftRepository workShiftRepository;
    PublicHolidayRepository publicHolidayRepository;

    record RawPunchRow(int rowNumber, String employeeCode, LocalDateTime timestamp, String direction) {
    }

    record DerivedResult(List<AttendanceUpsertItem> items,
            List<AttendanceImportErrorRow> errors, int singlePunchDays) {
    }

    @Transactional(readOnly = true)
    public DerivedResult deriveFile(YearMonth ym, boolean excel, InputStream in) {
        return derive(ym, excel ? readPunchExcel(in) : readPunchText(in));
    }

    private List<RawPunchRow> readPunchExcel(InputStream in) {
        return readExcel(in, (row, n) -> new RawPunchRow(n,
                emptyToNull(cellString(row.getCell(0))),
                cellDateTime(row.getCell(1), n),
                parseDirection(cellString(row.getCell(2)), n)));
    }

    private List<RawPunchRow> readPunchText(InputStream in) {
        return readText(in, (cols, n) -> {
            String timeText = col(cols, 1);
            return new RawPunchRow(n,
                    emptyToNull(col(cols, 0)),
                    timeText.isBlank() ? null : parseDateTime(timeText, n),
                    parseDirection(col(cols, 2), n));
        });
    }

    // Gom các lần quẹt theo (NV, ngày): vào = sớm nhất (ưu tiên IN), ra = muộn nhất (ưu tiên OUT).
    // Ngày trong lịch lễ suy ra HOLIDAY để hưởng hệ số lễ, thay vì PRESENT.
    DerivedResult derive(YearMonth ym, List<RawPunchRow> punches) {
        Map<String, Employee> employees = new HashMap<>();
        Map<String, List<RawPunchRow>> byDay = new TreeMap<>();
        List<AttendanceImportErrorRow> errors = new ArrayList<>();
        for (RawPunchRow p : punches) {
            if (p.employeeCode() == null || p.employeeCode().isBlank()) {
                errors.add(new AttendanceImportErrorRow(p.rowNumber(), null,
                        p.timestamp() == null ? null : p.timestamp().toLocalDate(),
                        "Mã nhân viên không được để trống"));
                continue;
            }
            if (p.timestamp() == null) {
                errors.add(new AttendanceImportErrorRow(p.rowNumber(), p.employeeCode(), null,
                        "Thiếu thời gian quẹt thẻ"));
                continue;
            }
            // Ca qua đêm (vd 22:00–06:00): lần quẹt trước 12h trưa thuộc ca của ngày
            // hôm trước để vào–ra cùng 1 ngày công. Kiểm tra tháng theo ngày công
            // (sau dồn ca) để quẹt ra rạng sáng mùng 1 không bị loại khỏi tháng trước.
            String code = p.employeeCode().trim();
            Employee employee = employees.computeIfAbsent(code, c -> employeeRepository
                    .findByCodeAndIsDeletedFalse(c).orElse(null));
            if (employee == null) {
                errors.add(new AttendanceImportErrorRow(p.rowNumber(), code,
                        p.timestamp().toLocalDate(),
                        "Mã nhân viên %s không tồn tại, yêu cầu thêm hồ sơ trước".formatted(code)));
                continue;
            }
            LocalDate day = p.timestamp().toLocalDate();
            WorkShift shift = shiftOf(employees.get(code));
            if (isOvernight(shift) && p.timestamp().toLocalTime().isBefore(LocalTime.NOON)) {
                day = day.minusDays(1);
            }
            if (!YearMonth.from(day).equals(ym)) {
                errors.add(new AttendanceImportErrorRow(p.rowNumber(), code,
                        p.timestamp().toLocalDate(),
                        "Ngày %s không thuộc tháng %s".formatted(p.timestamp().toLocalDate(), ym)));
                continue;
            }
            byDay.computeIfAbsent(employee.getId() + "|" + day, k -> new ArrayList<>()).add(p);
        }
        List<AttendanceUpsertItem> items = new ArrayList<>();
        int singlePunchDays = 0;
        Set<LocalDate> holidays = new HashSet<>(publicHolidayRepository
                .findByHolidayDateBetween(ym.atDay(1), ym.atEndOfMonth()).stream()
                .map(PublicHoliday::getHolidayDate).toList());
        for (Map.Entry<String, List<RawPunchRow>> entry : byDay.entrySet()) {
            List<RawPunchRow> day = entry.getValue();
            // Ngày công là ngày đã dồn ca (khóa map), không phải ngày quẹt của lần
            // vào — quẹt lẻ sau nửa đêm vẫn thuộc ca hôm trước
            LocalDate workDay = LocalDate.parse(entry.getKey().split("\\|", 2)[1]);
            String code = day.get(0).employeeCode().trim();
            WorkShift shift = shiftOf(employees.get(code));
            List<LocalDateTime> ins = day.stream()
                    .filter(p -> "IN".equals(p.direction()))
                    .map(RawPunchRow::timestamp).sorted().toList();
            List<LocalDateTime> outs = day.stream()
                    .filter(p -> "OUT".equals(p.direction()))
                    .map(RawPunchRow::timestamp).sorted().toList();
            List<LocalDateTime> all = day.stream().map(RawPunchRow::timestamp).sorted().toList();
            LocalDateTime in = ins.isEmpty() ? all.get(0) : ins.get(0);
            LocalDateTime out = outs.isEmpty()
                    ? (all.size() > 1 ? all.get(all.size() - 1) : null)
                    : outs.get(outs.size() - 1);
            if (out != null && !out.isAfter(in)) {
                out = null;
            }
            items.add(deriveDay(code, workDay, in, out, shift, holidays.contains(workDay)));
            if (out == null) {
                singlePunchDays++;
            }
        }
        return new DerivedResult(items, errors, singlePunchDays);
    }

    private AttendanceUpsertItem deriveDay(String code, LocalDate workDay, LocalDateTime in, LocalDateTime out,
            WorkShift shift, boolean isHoliday) {
        LocalTime start = shift.getWorkStart();
        LocalTime end = shift.getWorkEnd();
        long workedMinutes = 0;
        long earlyMinutes = 0;
        long lateOutMinutes = 0;
        if (out != null) {
            workedMinutes = ChronoUnit.MINUTES.between(in, out) - lunchOverlap(in, out, shift);
            workedMinutes = Math.max(workedMinutes, 0);
            earlyMinutes = Math.max(ChronoUnit.MINUTES.between(in.toLocalTime(), start), 0);
            lateOutMinutes = Math.max(ChronoUnit.MINUTES.between(end, out.toLocalTime()), 0);
        }
        BigDecimal standardMinutes = shift.getStandardHours().multiply(BigDecimal.valueOf(60));
        BigDecimal halfMinutes = shift.getHalfDayHours().multiply(BigDecimal.valueOf(60));
        BigDecimal workAmount;
        if (BigDecimal.valueOf(workedMinutes).compareTo(standardMinutes) >= 0) {
            workAmount = BigDecimal.ONE;
        } else if (BigDecimal.valueOf(workedMinutes).compareTo(halfMinutes) >= 0) {
            workAmount = new BigDecimal("0.5");
        } else {
            workAmount = BigDecimal.ZERO;
        }
        long otRaw = earlyMinutes + lateOutMinutes;
        BigDecimal otHours = otRaw >= shift.getOtMinMinutes()
                ? BigDecimal.valueOf((otRaw / 30) * 0.5)
                : BigDecimal.ZERO;
        // Giờ đêm (22h–6h): OT đêm là phần giao của giờ đêm với giờ OT
        BigDecimal nightTotal = out == null ? BigDecimal.ZERO
                : BigDecimal.valueOf((nightOverlap(in, out) / 30) * 0.5);
        BigDecimal nightOtHours = nightTotal.min(otHours);
        BigDecimal nightHours = nightTotal.subtract(nightOtHours);
        int grace = shift.getGraceLateMinutes();
        int lateMinutes = (int) Math.max(
                ChronoUnit.MINUTES.between(start, in.toLocalTime()) - grace, 0);
        int earlyLeaveMinutes = out == null ? 0 : (int) Math.max(
                ChronoUnit.MINUTES.between(out.toLocalTime(), end) - grace, 0);
        return new AttendanceUpsertItem(code, workDay, workAmount, otHours,
                nightHours, nightOtHours,
                (isHoliday ? AttendanceStatus.HOLIDAY : AttendanceStatus.PRESENT).name(), in.toLocalTime(),
                out == null ? null : out.toLocalTime(), lateMinutes, earlyLeaveMinutes);
    }

    // Số phút giao giữa khoảng quẹt và khung đêm 22h–6h (BLLĐ: làm việc vào ban đêm)
    private long nightOverlap(LocalDateTime in, LocalDateTime out) {
        LocalDate day = in.toLocalDate();
        LocalDateTime windowStart = LocalDateTime.of(day, LocalTime.of(22, 0));
        LocalDateTime windowEnd = LocalDateTime.of(day.plusDays(1), LocalTime.of(6, 0));
        if (in.toLocalTime().isBefore(LocalTime.of(6, 0))) {
            // vào ca từ sau nửa đêm: khung đêm tính từ tối hôm trước
            windowStart = windowStart.minusDays(1);
            windowEnd = windowEnd.minusDays(1);
        }
        LocalDateTime start = in.isAfter(windowStart) ? in : windowStart;
        LocalDateTime end = out.isBefore(windowEnd) ? out : windowEnd;
        return Math.max(ChronoUnit.MINUTES.between(start, end), 0);
    }

    private long lunchOverlap(LocalDateTime in, LocalDateTime out, WorkShift shift) {
        if (shift.getLunchStart() == null || shift.getLunchEnd() == null) {
            return 0;
        }
        LocalDateTime lunchStart = LocalDateTime.of(in.toLocalDate(), shift.getLunchStart());
        LocalDateTime lunchEnd = LocalDateTime.of(in.toLocalDate(), shift.getLunchEnd());
        LocalDateTime overlapStart = in.isAfter(lunchStart) ? in : lunchStart;
        LocalDateTime overlapEnd = out.isBefore(lunchEnd) ? out : lunchEnd;
        return Math.max(ChronoUnit.MINUTES.between(overlapStart, overlapEnd), 0);
    }

    private WorkShift shiftOf(Employee employee) {
        if (employee.getShift() != null) {
            return employee.getShift();
        }
        return defaultShift();
    }

    // Ca qua đêm: giờ tan không sau giờ vào (vd 22:00–06:00)
    boolean isOvernight(WorkShift shift) {
        return !shift.getWorkEnd().isAfter(shift.getWorkStart());
    }

    private WorkShift defaultShift() {
        return workShiftRepository.findByDefaultShiftTrue()
                .orElseThrow(() -> new AppException("SHIFT_NOT_CONFIGURED",
                        "Chưa cấu hình ca làm việc mặc định", HttpStatus.CONFLICT));
    }
}
