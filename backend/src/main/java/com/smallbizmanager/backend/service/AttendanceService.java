package com.smallbizmanager.backend.service;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.math.BigDecimal;
import java.time.DayOfWeek;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.YearMonth;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.Function;
import java.util.stream.Collectors;

import org.apache.poi.ss.usermodel.Row;
import org.apache.poi.ss.usermodel.Sheet;
import org.apache.poi.ss.usermodel.Workbook;
import org.apache.poi.xssf.usermodel.XSSFWorkbook;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.multipart.MultipartFile;

import com.smallbizmanager.backend.dto.request.AttendanceImportConfirmRequest;
import com.smallbizmanager.backend.dto.request.AttendanceSaveRequest;
import com.smallbizmanager.backend.dto.request.AttendanceUpsertItem;
import com.smallbizmanager.backend.dto.response.AttendanceCellResponse;
import com.smallbizmanager.backend.dto.response.AttendanceAutoImportResponse;
import com.smallbizmanager.backend.dto.response.AttendanceImportErrorRow;
import com.smallbizmanager.backend.dto.response.AttendanceImportPreviewResponse;
import com.smallbizmanager.backend.dto.response.AttendanceImportResultResponse;
import com.smallbizmanager.backend.dto.response.AttendanceRowResponse;
import com.smallbizmanager.backend.dto.response.AttendanceTableResponse;
import com.smallbizmanager.backend.entity.Attendance;
import com.smallbizmanager.backend.entity.AttendancePeriod;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.entity.PublicHoliday;
import com.smallbizmanager.backend.entity.SalaryRule;
import com.smallbizmanager.backend.entity.User;
import com.smallbizmanager.backend.enums.AttendanceStatus;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.AttendancePeriodRepository;
import com.smallbizmanager.backend.repository.AttendanceRepository;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.PublicHolidayRepository;
import com.smallbizmanager.backend.repository.SalaryRuleRepository;
import com.smallbizmanager.backend.repository.UserRepository;

import static com.smallbizmanager.backend.util.ImportFileUtil.cellDate;
import static com.smallbizmanager.backend.util.ImportFileUtil.cellDateTime;
import static com.smallbizmanager.backend.util.ImportFileUtil.cellDecimal;
import static com.smallbizmanager.backend.util.ImportFileUtil.cellString;
import static com.smallbizmanager.backend.util.ImportFileUtil.col;
import static com.smallbizmanager.backend.util.ImportFileUtil.emptyToNull;
import static com.smallbizmanager.backend.util.ImportFileUtil.parseDate;
import static com.smallbizmanager.backend.util.ImportFileUtil.parseDateTime;
import static com.smallbizmanager.backend.util.ImportFileUtil.parseDecimal;
import static com.smallbizmanager.backend.util.ImportFileUtil.readExcel;
import static com.smallbizmanager.backend.util.ImportFileUtil.readText;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class AttendanceService {

    AttendanceRepository attendanceRepository;
    AttendancePeriodRepository attendancePeriodRepository;
    PublicHolidayRepository publicHolidayRepository;
    EmployeeRepository employeeRepository;
    UserRepository userRepository;
    SalaryRuleRepository salaryRuleRepository;
    AttendanceDeriveService attendanceDeriveService;
    PayrollService payrollService;

    // Ngày nghỉ hằng tuần do doanh nghiệp chọn (CALC.WEEKLY_REST_DAY 1–7 ISO,
    // mặc định Chủ nhật — Đ111 BLLĐ); DB cũ chưa seed thì dùng Chủ nhật
    DayOfWeek weeklyRestDay() {
        return salaryRuleRepository.findAll().stream()
                .filter(r -> "CALC".equals(r.getRuleType()) && "WEEKLY_REST_DAY".equals(r.getRuleKey()))
                .max(Comparator.comparing(SalaryRule::getEffectiveFrom))
                .map(r -> {
                    int v = r.getRuleValue().intValue();
                    return (v >= 1 && v <= 7) ? DayOfWeek.of(v) : DayOfWeek.SUNDAY;
                })
                .orElse(DayOfWeek.SUNDAY);
    }

    // lấy bảng công của tháng, kèm tổng công/OT/nghỉ
    @Transactional(readOnly = true)
    public AttendanceTableResponse getTable(String month) {
        YearMonth ym = parseMonth(month);
        return buildTable(ym);
    }

    // lưu chấm công nhập tay
    @Transactional
    public AttendanceTableResponse saveManual(AttendanceSaveRequest request) {
        YearMonth ym = parseMonth(request.month());
        requireNotFinalized(ym.toString());
        if (request.items() == null || request.items().isEmpty()) {
            throw new AppException("EMPTY_ITEMS", "Danh sách chấm công không được để trống", HttpStatus.BAD_REQUEST);
        }
        for (AttendanceUpsertItem item : request.items()) {
            upsert(resolve(item, ym));
        }
        return buildTable(ym);
    }

    // file excel mẫu: mỗi NV mỗi ngày 1 dòng, để sẵn 1 công
    @Transactional(readOnly = true)
    public byte[] buildTemplate(String month) {
        YearMonth ym = parseMonth(month);
        List<Employee> employees = employeeRepository.findByIsDeletedFalseOrderByCodeAsc();
        try (Workbook wb = new XSSFWorkbook(); ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            Sheet sheet = wb.createSheet("ChamCong-" + ym);
            String[] headers = {"Mã NV", "Họ tên", "Ngày (yyyy-MM-dd)", "Số công (0-1)", "Giờ OT",
                    "Giờ đêm", "Giờ OT đêm", "Trạng thái"};
            Row header = sheet.createRow(0);
            for (int i = 0; i < headers.length; i++) {
                header.createCell(i).setCellValue(headers[i]);
            }
            int r = 1;
            for (Employee emp : employees) {
                for (int d = 1; d <= ym.lengthOfMonth(); d++) {
                    Row row = sheet.createRow(r++);
                    row.createCell(0).setCellValue(emp.getCode());
                    row.createCell(1).setCellValue(emp.getFullName());
                    row.createCell(2).setCellValue(ym.atDay(d).toString());
                    row.createCell(3).setCellValue(1);
                    row.createCell(4).setCellValue(0);
                    row.createCell(5).setCellValue(0);
                    row.createCell(6).setCellValue(0);
                    row.createCell(7).setCellValue(AttendanceStatus.PRESENT.name());
                }
            }
            for (int i = 0; i < headers.length; i++) {
                sheet.autoSizeColumn(i);
            }
            wb.write(out);
            return out.toByteArray();
        } catch (IOException e) {
            throw new AppException("TEMPLATE_FAILED", "Không tạo được file Excel mẫu", HttpStatus.INTERNAL_SERVER_ERROR);
        }
    }

    // đọc file rồi trả preview, chưa ghi db
    // máy chấm công hay nhả csv/txt nên nhận luôn cho tiện
    @Transactional(readOnly = true)
    public AttendanceImportPreviewResponse previewImport(String month, MultipartFile file) {
        YearMonth ym = parseMonth(month);
        ImportFormat format = requireImportFile(file.getOriginalFilename(), file.isEmpty());
        List<RawRow> rawRows = readUpload(file, format, "File không có dữ liệu chấm công");
        List<AttendanceUpsertItem> items = new ArrayList<>();
        List<Integer> numbers = new ArrayList<>();
        for (RawRow raw : rawRows) {
            items.add(new AttendanceUpsertItem(raw.employeeCode(), raw.workDate(), raw.workAmount(),
                    raw.otHours(), raw.nightHours(), raw.nightOtHours(), raw.status(), null, null));
            numbers.add(raw.rowNumber());
        }
        return toPreview(ym, items, numbers, List.of());
    }

    private List<RawRow> readUpload(MultipartFile file, ImportFormat format, String emptyMessage) {
        try {
            List<RawRow> rawRows = format == ImportFormat.EXCEL
                    ? readExcelRows(file.getInputStream())
                    : readTextRows(file.getInputStream());
            if (rawRows.isEmpty()) {
                throw new AppException("EMPTY_FILE", emptyMessage, HttpStatus.BAD_REQUEST);
            }
            return rawRows;
        } catch (IOException e) {
            throw new AppException("INVALID_FILE_FORMAT",
                    "Không đọc được file, vui lòng kiểm tra lại", HttpStatus.BAD_REQUEST);
        }
    }

    // validate từng dòng đã có (mã NV, ngày thuộc tháng), giữ số dòng để báo lỗi
    private AttendanceImportPreviewResponse toPreview(YearMonth ym, List<AttendanceUpsertItem> items,
            List<Integer> numbers, List<AttendanceImportErrorRow> errors) {
        List<AttendanceUpsertItem> validRows = new ArrayList<>();
        List<AttendanceImportErrorRow> errorRows = new ArrayList<>(errors);
        for (int i = 0; i < items.size(); i++) {
            AttendanceUpsertItem item = items.get(i);
            try {
                resolve(item, ym);
                validRows.add(item);
            } catch (AppException e) {
                errorRows.add(new AttendanceImportErrorRow(numbers.get(i),
                        item.employeeCode(), item.workDate(), e.getMessage()));
            }
        }
        return new AttendanceImportPreviewResponse(validRows, errorRows, validRows.size(), errorRows.size());
    }

    // lưu từng dòng đã có, dòng lỗi gom lại chứ không rollback dòng đúng
    private int importItems(YearMonth ym, List<AttendanceUpsertItem> items,
            List<Integer> numbers, List<AttendanceImportErrorRow> errors) {
        int imported = 0;
        for (int i = 0; i < items.size(); i++) {
            AttendanceUpsertItem item = items.get(i);
            try {
                upsert(resolve(item, ym));
                imported++;
            } catch (AppException e) {
                errors.add(new AttendanceImportErrorRow(numbers.get(i),
                        item.employeeCode(), item.workDate(), e.getMessage()));
            }
        }
        return imported;
    }

    private List<Integer> zeros(int n) {
        return java.util.Collections.nCopies(n, 0);
    }

    private List<Integer> sequences(int n) {
        List<Integer> numbers = new ArrayList<>();
        for (int i = 1; i <= n; i++) {
            numbers.add(i);
        }
        return numbers;
    }

    private AttendanceAutoImportResponse failed(String filename, String month, int skipped, String message) {
        return new AttendanceAutoImportResponse(filename, month, 0, skipped, "FAILED", message);
    }

    private AttendanceAutoImportResponse importResult(String filename, YearMonth ym, int imported,
            List<AttendanceImportErrorRow> errors, String unit, int singlePunchDays) {
        String status = errors.isEmpty() ? "IMPORTED" : "PARTIAL";
        String message = errors.isEmpty()
                ? "Nhập %d %s thành công".formatted(imported, unit)
                : "Nhập %d %s thành công, %d dòng lỗi".formatted(imported, unit, errors.size());
        if (singlePunchDays > 0) {
            message += " (%d ngày thiếu giờ ra, công = 0)".formatted(singlePunchDays);
        }
        return new AttendanceAutoImportResponse(filename, ym.toString(), imported, errors.size(), status, message);
    }

    // bấm xác nhận: dòng nào hợp lệ thì lưu, dòng lỗi trả về để sửa
    @Transactional
    public AttendanceImportResultResponse confirmImport(AttendanceImportConfirmRequest request) {
        YearMonth ym = parseMonth(request.month());
        requireNotFinalized(ym.toString());
        if (request.rows() == null || request.rows().isEmpty()) {
            throw new AppException("EMPTY_ITEMS", "Danh sách dòng hợp lệ không được để trống", HttpStatus.BAD_REQUEST);
        }
        List<AttendanceImportErrorRow> errors = new ArrayList<>();
        int imported = importItems(ym, request.rows(), sequences(request.rows().size()), errors);
        return new AttendanceImportResultResponse(imported, errors.size(), errors);
    }

    // chốt công là khóa luôn tháng đó
    @Transactional
    public void finalizeMonth(String month, Long userId) {
        YearMonth ym = parseMonth(month);
        AttendancePeriod period = attendancePeriodRepository.findById(ym.toString()).orElse(null);
        if (period != null && period.isFinalized()) {
            throw new AppException("ATTENDANCE_ALREADY_FINALIZED",
                    "Bảng công tháng %s đã chốt".formatted(ym), HttpStatus.CONFLICT);
        }
        if (period == null) {
            period = new AttendancePeriod();
            period.setPeriod(ym.toString());
        }
        User me = userRepository.findById(userId)
                .orElseThrow(() -> new AppException("USER_NOT_FOUND", "Không tìm thấy tài khoản", HttpStatus.NOT_FOUND));
        period.setFinalized(true);
        period.setFinalizedAt(java.time.Instant.now());
        period.setFinalizedBy(me);
        attendancePeriodRepository.save(period);
    }

    // mở khóa để sửa lại, quyền admin chặn ở controller.
    // Kỳ đã chốt lương thì không mở (tránh công và lương đã trả lệch nhau
    // mà bảng chốt không tính lại).
    @Transactional
    public void unlockMonth(String month) {
        YearMonth ym = parseMonth(month);
        AttendancePeriod period = attendancePeriodRepository.findById(ym.toString()).orElse(null);
        if (period == null || !period.isFinalized()) {
            throw new AppException("ATTENDANCE_NOT_FINALIZED",
                    "Bảng công tháng %s chưa chốt".formatted(ym), HttpStatus.CONFLICT);
        }
        payrollService.requirePeriodEditable(ym.toString());
        period.setFinalized(false);
        period.setFinalizedAt(null);
        period.setFinalizedBy(null);
        attendancePeriodRepository.save(period);
    }

    boolean isFinalized(String period) {
        return attendancePeriodRepository.findById(period)
                .map(AttendancePeriod::isFinalized).orElse(false);
    }

    private void requireNotFinalized(String period) {
        if (isFinalized(period)) {
            throw new AppException("ATTENDANCE_FINALIZED",
                    "Bảng công tháng %s đã chốt, cần Mở khóa để sửa".formatted(period), HttpStatus.CONFLICT);
        }
    }

    private AttendanceTableResponse buildTable(YearMonth ym) {
        LocalDate start = ym.atDay(1);
        LocalDate end = ym.atEndOfMonth();
        List<Employee> employees = employeeRepository.findByIsDeletedFalseOrderByCodeAsc();
        Map<String, Attendance> records = attendanceRepository.findByWorkDateBetween(start, end).stream()
                .collect(Collectors.toMap(
                        a -> a.getEmployee().getId() + "|" + a.getWorkDate(),
                        Function.identity(),
                        (a, b) -> a));
        // Ngày không có dòng chỉ tính vắng khi là ngày làm việc (trừ ngày nghỉ tuần và lễ)
        Set<LocalDate> holidays = new HashSet<>(publicHolidayRepository
                .findByHolidayDateBetween(start, end).stream().map(PublicHoliday::getHolidayDate).toList());
        DayOfWeek restDay = weeklyRestDay();
        List<AttendanceRowResponse> rows = new ArrayList<>();
        List<String> warnings = new ArrayList<>();
        for (Employee emp : employees) {
            List<AttendanceCellResponse> cells = new ArrayList<>();
            BigDecimal totalWork = BigDecimal.ZERO;
            BigDecimal totalOt = BigDecimal.ZERO;
            long leaveDays = 0;
            long absentDays = 0;
            for (int d = 1; d <= ym.lengthOfMonth(); d++) {
                LocalDate date = ym.atDay(d);
                Attendance a = records.get(emp.getId() + "|" + date);
                if (a == null) {
                    if (date.getDayOfWeek() != restDay && !holidays.contains(date)) {
                        absentDays++;
                    }
                    cells.add(new AttendanceCellResponse(date, null, null, null));
                } else {
                    totalWork = totalWork.add(orZero(a.getWorkAmount()));
                    totalOt = totalOt.add(orZero(a.getOtHours()));
                    if (a.getStatus() == AttendanceStatus.LEAVE) {
                        leaveDays++;
                    } else if (a.getStatus() == AttendanceStatus.ABSENT) {
                        absentDays++;
                    }
                    cells.add(new AttendanceCellResponse(date, a.getWorkAmount(), a.getOtHours(),
                            a.getNightHours(), a.getNightOtHours(),
                            a.getStatus(), a.getCheckIn(), a.getCheckOut(),
                            a.getLateMinutes(), a.getEarlyLeaveMinutes()));
                }
            }
            // công mà nhiều hơn số ngày trong tháng thì báo
            if (totalWork.compareTo(BigDecimal.valueOf(ym.lengthOfMonth())) > 0) {
                warnings.add("NV %s (%s): Tổng công vượt quá số ngày trong tháng"
                        .formatted(emp.getCode(), emp.getFullName()));
            }
            rows.add(new AttendanceRowResponse(emp.getId(), emp.getCode(), emp.getFullName(),
                    cells, totalWork, totalOt, leaveDays, absentDays));
        }
        return new AttendanceTableResponse(ym.toString(), ym.lengthOfMonth(), isFinalized(ym.toString()), rows, warnings);
    }

    private record ResolvedItem(Employee employee, LocalDate workDate, BigDecimal workAmount,
            BigDecimal otHours, BigDecimal nightHours, BigDecimal nightOtHours,
            AttendanceStatus status, java.time.LocalTime checkIn,
            java.time.LocalTime checkOut, int lateMinutes, int earlyLeaveMinutes) {
    }

    private ResolvedItem resolve(AttendanceUpsertItem item, YearMonth ym) {
        if (item == null || item.employeeCode() == null || item.employeeCode().isBlank()) {
            throw new AppException("EMPLOYEE_REQUIRED", "Mã nhân viên không được để trống", HttpStatus.BAD_REQUEST);
        }
        String code = item.employeeCode().trim();
        Employee employee = employeeRepository.findByCodeAndIsDeletedFalse(code)
                .orElseThrow(() -> new AppException("EMPLOYEE_NOT_FOUND",
                        "Mã nhân viên %s không tồn tại, yêu cầu thêm hồ sơ trước".formatted(code),
                        HttpStatus.NOT_FOUND));
        if (item.workDate() == null) {
            throw new AppException("WORK_DATE_REQUIRED", "Ngày chấm công không được để trống", HttpStatus.BAD_REQUEST);
        }
        if (!YearMonth.from(item.workDate()).equals(ym)) {
            throw new AppException("DATE_OUT_OF_MONTH",
                    "Ngày %s không thuộc tháng %s".formatted(item.workDate(), ym), HttpStatus.BAD_REQUEST);
        }
        BigDecimal workAmount = item.workAmount() == null ? BigDecimal.ONE : item.workAmount();
        if (workAmount.compareTo(BigDecimal.ZERO) < 0 || workAmount.compareTo(BigDecimal.ONE) > 0) {
            throw new AppException("INVALID_WORK_AMOUNT",
                    "Số công phải nằm trong khoảng 0–1", HttpStatus.BAD_REQUEST);
        }
        BigDecimal otHours = item.otHours() == null ? BigDecimal.ZERO : item.otHours();
        if (otHours.compareTo(BigDecimal.ZERO) < 0) {
            throw new AppException("INVALID_OT_HOURS", "Số giờ tăng ca không hợp lệ", HttpStatus.BAD_REQUEST);
        }
        BigDecimal nightHours = item.nightHours() == null ? BigDecimal.ZERO : item.nightHours();
        if (nightHours.compareTo(BigDecimal.ZERO) < 0) {
            throw new AppException("INVALID_NIGHT_HOURS", "Số giờ làm đêm không hợp lệ", HttpStatus.BAD_REQUEST);
        }
        BigDecimal nightOtHours = item.nightOtHours() == null ? BigDecimal.ZERO : item.nightOtHours();
        if (nightOtHours.compareTo(BigDecimal.ZERO) < 0) {
            throw new AppException("INVALID_NIGHT_OT_HOURS", "Số giờ tăng ca ban đêm không hợp lệ", HttpStatus.BAD_REQUEST);
        }
        if (nightOtHours.compareTo(otHours) > 0) {
            throw new AppException("NIGHT_OT_EXCEEDS_OT",
                    "Giờ tăng ca ban đêm không vượt quá tổng giờ tăng ca", HttpStatus.BAD_REQUEST);
        }
        AttendanceStatus status = parseStatus(item.status());
        if (status == null) {
            status = workAmount.compareTo(BigDecimal.ZERO) == 0 ? AttendanceStatus.ABSENT : AttendanceStatus.PRESENT;
        }
        if (status == AttendanceStatus.ABSENT && workAmount.compareTo(BigDecimal.ZERO) > 0) {
            throw new AppException("ABSENT_HAS_WORK",
                    "Trạng thái Vắng thì số công phải bằng 0", HttpStatus.BAD_REQUEST);
        }
        if (status == AttendanceStatus.STOPPAGE
                && (workAmount.compareTo(BigDecimal.ZERO) > 0 || otHours.compareTo(BigDecimal.ZERO) > 0
                        || nightHours.compareTo(BigDecimal.ZERO) > 0
                        || nightOtHours.compareTo(BigDecimal.ZERO) > 0)) {
            throw new AppException("STOPPAGE_HAS_WORK",
                    "Ngày ngừng việc không ghi công và giờ tăng ca (kể cả giờ đêm), lương ngừng tính riêng",
                    HttpStatus.BAD_REQUEST);
        }
        return new ResolvedItem(employee, item.workDate(), workAmount, otHours,
                nightHours, nightOtHours, status,
                item.checkIn(), item.checkOut(),
                item.lateMinutes() == null ? 0 : item.lateMinutes(),
                item.earlyLeaveMinutes() == null ? 0 : item.earlyLeaveMinutes());
    }

    private void upsert(ResolvedItem r) {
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
        attendance.setNightHours(r.nightHours());
        attendance.setNightOtHours(r.nightOtHours());
        attendance.setStatus(r.status());
        attendance.setCheckIn(r.checkIn());
        attendance.setCheckOut(r.checkOut());
        attendance.setLateMinutes(r.lateMinutes());
        attendance.setEarlyLeaveMinutes(r.earlyLeaveMinutes());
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
                    "Trạng thái không hợp lệ (PRESENT/ABSENT/LEAVE/HOLIDAY/STOPPAGE)", HttpStatus.BAD_REQUEST);
        }
    }

    YearMonth parseMonth(String month) {
        if (month == null || month.isBlank()) {
            throw new AppException("MONTH_REQUIRED", "Vui lòng chọn tháng chấm công", HttpStatus.BAD_REQUEST);
        }
        try {
            return YearMonth.parse(month.trim());
        } catch (Exception e) {
            throw new AppException("INVALID_MONTH",
                    "Kỳ công phải có định dạng yyyy-MM (ví dụ 2026-09)", HttpStatus.BAD_REQUEST);
        }
    }

    private enum ImportFormat {
        EXCEL, TEXT
    }

    private ImportFormat requireImportFile(String originalFilename, boolean empty) {
        if (originalFilename == null && empty) {
            throw new AppException("EMPTY_FILE", "Vui lòng chọn file để nhập", HttpStatus.BAD_REQUEST);
        }
        String name = originalFilename == null ? "" : originalFilename.toLowerCase();
        if (name.endsWith(".xlsx") || name.endsWith(".xls")) {
            return ImportFormat.EXCEL;
        }
        if (name.endsWith(".csv") || name.endsWith(".txt")) {
            return ImportFormat.TEXT;
        }
        throw new AppException("INVALID_FILE_FORMAT",
                "Vui lòng upload file Excel (.xlsx, .xls) hoặc CSV (.csv, .txt)", HttpStatus.BAD_REQUEST);
    }

    // job quét inbox xài chung: tự moi kỳ công từ tên file
    // vd maychamcong_2026-09.csv; file lỗi thì trả FAILED
    // để watcher quăng sang thư mục lỗi
    @Transactional
    public AttendanceAutoImportResponse importFile(String filename, InputStream in) {
        YearMonth ym;
        try {
            ym = extractMonthFromFilename(filename);
        } catch (AppException e) {
            return failed(filename, null, 0, e.getMessage());
        }
        List<RawRow> rawRows;
        try {
            ImportFormat format = requireImportFile(filename, false);
            rawRows = format == ImportFormat.EXCEL ? readExcelRows(in) : readTextRows(in);
        } catch (AppException e) {
            return failed(filename, ym.toString(), 0, e.getMessage());
        }
        if (rawRows.isEmpty()) {
            return failed(filename, ym.toString(), 0, "File không có dữ liệu chấm công");
        }
        if (isFinalized(ym.toString())) {
            return failed(filename, ym.toString(), rawRows.size(), "Bảng công tháng %s đã chốt".formatted(ym));
        }
        List<AttendanceUpsertItem> items = new ArrayList<>();
        List<Integer> numbers = new ArrayList<>();
        for (RawRow raw : rawRows) {
            items.add(new AttendanceUpsertItem(raw.employeeCode(), raw.workDate(), raw.workAmount(),
                    raw.otHours(), raw.nightHours(), raw.nightOtHours(), raw.status(), null, null));
            numbers.add(raw.rowNumber());
        }
        List<AttendanceImportErrorRow> errors = new ArrayList<>();
        int imported = importItems(ym, items, numbers, errors);
        return importResult(filename, ym, imported, errors, "dòng", 0);
    }

    // file quẹt thẻ thô trong thư mục raw/: mã NV + giờ + IN/OUT,
    // suy ra công/OT theo ca rồi nhập như file thường
    @Transactional
    public AttendanceAutoImportResponse importRawFile(String filename, InputStream in) {
        YearMonth ym;
        try {
            ym = extractMonthFromFilename(filename);
        } catch (AppException e) {
            return failed(filename, null, 0, e.getMessage());
        }
        AttendanceDeriveService.DerivedResult derived;
        try {
            ImportFormat format = requireImportFile(filename, false);
            derived = attendanceDeriveService.deriveFile(ym, format == ImportFormat.EXCEL, in);
        } catch (AppException e) {
            return failed(filename, ym.toString(), 0, e.getMessage());
        }
        if (derived.items().isEmpty() && derived.errors().isEmpty()) {
            return failed(filename, ym.toString(), 0, "File không có dữ liệu quẹt thẻ");
        }
        if (isFinalized(ym.toString())) {
            return failed(filename, ym.toString(),
                    derived.items().size() + derived.errors().size(),
                    "Bảng công tháng %s đã chốt".formatted(ym));
        }
        List<AttendanceImportErrorRow> errors = new ArrayList<>(derived.errors());
        int imported = importItems(ym, derived.items(), zeros(derived.items().size()), errors);
        return importResult(filename, ym, imported, errors, "ngày công", derived.singlePunchDays());
    }

    // coi trước file quẹt thẻ up tay: đọc + suy công, chưa lưu
    @Transactional(readOnly = true)
    public AttendanceImportPreviewResponse previewRaw(String month, MultipartFile file) {
        YearMonth ym = parseMonth(month);
        ImportFormat format = requireImportFile(file.getOriginalFilename(), file.isEmpty());
        AttendanceDeriveService.DerivedResult derived;
        try {
            derived = attendanceDeriveService.deriveFile(ym, format == ImportFormat.EXCEL, file.getInputStream());
        } catch (IOException e) {
            throw new AppException("INVALID_FILE_FORMAT",
                    "Không đọc được file, vui lòng kiểm tra lại", HttpStatus.BAD_REQUEST);
        }
        if (derived.items().isEmpty() && derived.errors().isEmpty()) {
            throw new AppException("EMPTY_FILE", "File không có dữ liệu quẹt thẻ", HttpStatus.BAD_REQUEST);
        }
        // check lại mã NV với tháng cho chắc
        return toPreview(ym, derived.items(), zeros(derived.items().size()), derived.errors());
    }

    // moi kỳ công từ tên file, vd ZKT0_2026-09.csv
    YearMonth extractMonthFromFilename(String filename) {
        if (filename != null) {
            java.util.regex.Matcher m = java.util.regex.Pattern
                    .compile("(20\\d{2})-(0[1-9]|1[0-2])").matcher(filename);
            if (m.find()) {
                return YearMonth.parse(m.group(0));
            }
        }
        throw new AppException("INVALID_FILENAME",
                "Tên file phải chứa kỳ công yyyy-MM (ví dụ maychamcong_2026-09.csv)",
                HttpStatus.BAD_REQUEST);
    }

    private record RawRow(int rowNumber, String employeeCode, LocalDate workDate,
            BigDecimal workAmount, BigDecimal otHours, BigDecimal nightHours, BigDecimal nightOtHours,
            String status) {
    }

    private List<RawRow> readExcelRows(InputStream in) {
        return readExcel(in, (row, n) -> {
            String s5 = emptyToNull(cellString(row.getCell(5)));
            String s6 = emptyToNull(cellString(row.getCell(6)));
            String s7 = emptyToNull(cellString(row.getCell(7)));
            BigDecimal night;
            BigDecimal nightOt;
            String status;
            if (s7 == null && s6 == null && s5 != null && !isDecimal(s5)) {
                // file theo mẫu cũ 6 cột: cột 5 là trạng thái
                night = null;
                nightOt = null;
                status = s5;
            } else {
                night = cellDecimal(row.getCell(5), "Giờ đêm", n);
                nightOt = cellDecimal(row.getCell(6), "Giờ OT đêm", n);
                status = s7;
            }
            return new RawRow(n,
                    emptyToNull(cellString(row.getCell(0))),
                    cellDate(row.getCell(2), n),
                    cellDecimal(row.getCell(3), "Số công", n),
                    cellDecimal(row.getCell(4), "Giờ OT", n),
                    night, nightOt, status);
        });
    }

    // Tương thích mẫu cũ: cột 5 là chữ (trạng thái) mà cột 6–7 trống
    // thì hiểu là file 6 cột cũ, không phải giờ đêm
    private boolean isDecimal(String text) {
        try {
            new BigDecimal(text.replace(",", "."));
            return true;
        } catch (NumberFormatException e) {
            return false;
        }
    }

    // csv/txt của máy chấm công: 8 cột y như template excel,
    // tab, chấm phẩy hay phẩy thì nhìn dòng đầu là biết
    private List<RawRow> readTextRows(InputStream in) {
        return readText(in, (cols, n) -> {
            String dateText = col(cols, 2);
            String workText = col(cols, 3);
            String otText = col(cols, 4);
            String nightText = col(cols, 5);
            String nightOtText = col(cols, 6);
            String statusText = col(cols, 7);
            if (statusText.isBlank() && nightOtText.isBlank()
                    && !nightText.isBlank() && !isDecimal(nightText)) {
                // file theo mẫu cũ 6 cột: cột 5 là trạng thái
                statusText = nightText;
                nightText = "";
                nightOtText = "";
            }
            return new RawRow(n,
                    emptyToNull(col(cols, 0)),
                    dateText.isBlank() ? null : parseDate(dateText, n),
                    workText.isBlank() ? null : parseDecimal(workText, "Số công", n),
                    otText.isBlank() ? null : parseDecimal(otText, "Giờ OT", n),
                    nightText.isBlank() ? null : parseDecimal(nightText, "Giờ đêm", n),
                    nightOtText.isBlank() ? null : parseDecimal(nightOtText, "Giờ OT đêm", n),
                    emptyToNull(statusText));
        });
    }


    private BigDecimal orZero(BigDecimal value) {
        return value == null ? BigDecimal.ZERO : value;
    }
}
