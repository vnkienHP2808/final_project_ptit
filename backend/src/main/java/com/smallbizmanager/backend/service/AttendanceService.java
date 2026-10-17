package com.smallbizmanager.backend.service;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.YearMonth;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.function.Function;
import java.util.stream.Collectors;

import org.apache.poi.ss.usermodel.Row;
import org.apache.poi.ss.usermodel.Sheet;
import org.apache.poi.ss.usermodel.Workbook;
import org.apache.poi.xssf.usermodel.XSSFWorkbook;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.multipart.MultipartFile;

import com.smallbizmanager.backend.dto.request.AttendanceImportConfirmRequest;
import com.smallbizmanager.backend.dto.request.AttendanceSaveRequest;
import com.smallbizmanager.backend.dto.request.AttendanceStandardDaysRequest;
import com.smallbizmanager.backend.dto.request.AttendanceUpsertItem;
import com.smallbizmanager.backend.dto.response.AttendanceCellResponse;
import com.smallbizmanager.backend.dto.response.AttendanceImportErrorRow;
import com.smallbizmanager.backend.dto.response.AttendanceImportPreviewResponse;
import com.smallbizmanager.backend.dto.response.AttendanceImportResultResponse;
import com.smallbizmanager.backend.dto.response.AttendanceRowResponse;
import com.smallbizmanager.backend.dto.response.AttendanceTableResponse;
import com.smallbizmanager.backend.entity.Attendance;
import com.smallbizmanager.backend.entity.AttendanceMonth;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.enums.AttendanceStatus;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.AttendanceMonthRepository;
import com.smallbizmanager.backend.repository.AttendanceRepository;
import com.smallbizmanager.backend.repository.EmployeeRepository;

import static com.smallbizmanager.backend.util.ImportFileUtil.cellDate;
import static com.smallbizmanager.backend.util.ImportFileUtil.cellDecimal;
import static com.smallbizmanager.backend.util.ImportFileUtil.cellString;
import static com.smallbizmanager.backend.util.ImportFileUtil.col;
import static com.smallbizmanager.backend.util.ImportFileUtil.emptyToNull;
import static com.smallbizmanager.backend.util.ImportFileUtil.parseDate;
import static com.smallbizmanager.backend.util.ImportFileUtil.parseDecimal;
import static com.smallbizmanager.backend.util.ImportFileUtil.readExcel;
import static com.smallbizmanager.backend.util.ImportFileUtil.readText;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// UC17 rút gọn: bảng công tháng + nhập tay + nhập Excel đơn giản.
// Mỗi ngày 1 dòng (công 0-1, giờ OT, trạng thái); loại OT suy từ ngày khi tính
// lương (ngày nghỉ hằng tuần x2 theo Điều 55 NĐ 145/2020, lễ x3, còn lại x1.5)
// nên không cần cột riêng.
// Khóa công suy từ bảng lương: tháng đã có lương APPROVED/PAID thì không sửa.
@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class AttendanceService {

    AttendanceRepository attendanceRepository;
    AttendanceMonthRepository attendanceMonthRepository;
    EmployeeRepository employeeRepository;
    PayrollLockChecker payrollLockChecker;

    static final int DEFAULT_STANDARD_DAYS = 26;
    // trần làm thêm giờ/tháng/người (khoản 2 Điều 107 BLLĐ 2019) — chỉ cảnh báo, không chặn
    static final BigDecimal OT_MONTHLY_LIMIT = new BigDecimal("40");

    // lấy bảng công của tháng, kèm tổng công/OT/nghỉ; không truyền tháng thì lấy tháng hiện tại
    @Transactional(readOnly = true)
    public AttendanceTableResponse getTable(String month) {
        YearMonth ym = month == null || month.isBlank() ? YearMonth.now() : parseMonth(month);
        return buildTable(ym);
    }

    // lưu chấm công nhập tay
    @Transactional
    public AttendanceTableResponse saveManual(AttendanceSaveRequest request) {
        YearMonth ym = parseMonth(request.month());
        if (request.items() == null || request.items().isEmpty()) {
            throw new AppException("EMPTY_ITEMS", "Danh sách chấm công không được để trống", HttpStatus.BAD_REQUEST);
        }
        Map<String, Employee> employees = employeesByCode(request.items());
        // validate toàn bộ input trước rồi mới kiểm tra khóa lương,
        // tránh tháng khóa + dòng sai lại trả nhầm PAYROLL_LOCKED
        List<ResolvedItem> items = request.items().stream()
                .map(item -> resolve(item, ym, employees))
                .toList();
        requireEditable(ym);
        try {
            items.forEach(this::upsert);
            attendanceRepository.flush();
        } catch (DataIntegrityViolationException e) {
            // 2 request cùng sửa 1 (NV, ngày): unique (employee_id, work_date) chặn ở DB
            throw new AppException("DUPLICATE_ATTENDANCE",
                    "Chấm công vừa bị thay đổi bởi thao tác khác, vui lòng tải lại bảng",
                    HttpStatus.CONFLICT);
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
            String[] headers = {"Mã NV", "Họ tên", "Ngày (yyyy-MM-dd)", "Số công (0-1)", "Giờ OT", "Trạng thái"};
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
                    row.createCell(5).setCellValue(AttendanceStatus.PRESENT.name());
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
    @Transactional(readOnly = true)
    public AttendanceImportPreviewResponse previewImport(String month, MultipartFile file) {
        YearMonth ym = parseMonth(month);
        ImportFormat format = requireImportFile(file.getOriginalFilename(), file.isEmpty());
        List<RawRow> rawRows = readUpload(file, format, "File không có dữ liệu chấm công");
        List<AttendanceUpsertItem> items = new ArrayList<>();
        List<Integer> numbers = new ArrayList<>();
        for (RawRow raw : rawRows) {
            items.add(new AttendanceUpsertItem(raw.employeeCode(), raw.workDate(), raw.workAmount(),
                    raw.otHours(), raw.status(), raw.rowNumber()));
            numbers.add(raw.rowNumber());
        }
        return toPreview(ym, items, numbers, List.of());
    }

    // ngày công chuẩn do người dùng nhập (mặc định 26), tháng khóa lương thì không sửa
    @Transactional
    public AttendanceTableResponse updateStandardDays(AttendanceStandardDaysRequest request) {
        YearMonth ym = parseMonth(request.month());
        if (request.standardDays() == null || request.standardDays() < 1 || request.standardDays() > 31) {
            throw new AppException("INVALID_STANDARD_DAYS",
                    "Ngày công chuẩn phải từ 1 đến 31", HttpStatus.BAD_REQUEST);
        }
        requireEditable(ym);
        AttendanceMonth month = attendanceMonthRepository.findById(ym.toString())
                .orElseGet(() -> {
                    AttendanceMonth fresh = new AttendanceMonth();
                    fresh.setPeriod(ym.toString());
                    return fresh;
                });
        month.setStandardDays(request.standardDays());
        attendanceMonthRepository.save(month);
        return buildTable(ym);
    }

    // bấm xác nhận: dòng nào hợp lệ thì lưu, dòng lỗi trả về để sửa
    @Transactional
    public AttendanceImportResultResponse confirmImport(AttendanceImportConfirmRequest request) {
        YearMonth ym = parseMonth(request.month());
        if (request.rows() == null || request.rows().isEmpty()) {
            throw new AppException("EMPTY_ITEMS", "Danh sách dòng hợp lệ không được để trống", HttpStatus.BAD_REQUEST);
        }
        Map<String, Employee> employees = employeesByCode(request.rows());
        List<Integer> numbers = rowNumbers(request.rows());
        // validate từng dòng trước, dòng lỗi gom lại để trả về chứ không rollback dòng đúng
        List<AttendanceImportErrorRow> errors = new ArrayList<>();
        List<ResolvedItem> validRows = new ArrayList<>();
        for (int i = 0; i < request.rows().size(); i++) {
            AttendanceUpsertItem item = request.rows().get(i);
            try {
                validRows.add(resolve(item, ym, employees));
            } catch (AppException e) {
                errors.add(errorRow(numbers.get(i), item, e));
            }
        }
        int imported = 0;
        if (!validRows.isEmpty()) {
            // input đã hợp lệ mới thấy khóa lương; không có dòng nào lưu được thì chỉ trả lỗi dòng
            requireEditable(ym);
            validRows.forEach(this::upsert);
            imported = validRows.size();
        }
        return new AttendanceImportResultResponse(imported, errors.size(), errors);
    }

    // tháng đã có bảng lương duyệt/chốt thì khóa, không cho sửa công
    private void requireEditable(YearMonth ym) {
        if (payrollLockChecker.isLocked(ym.toString())) {
            throw new AppException("PAYROLL_LOCKED",
                    "Tháng %s đã có bảng lương duyệt/chốt, không được sửa chấm công".formatted(ym),
                    HttpStatus.CONFLICT);
        }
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
        Map<String, Employee> employees = employeesByCode(items);
        List<AttendanceUpsertItem> validRows = new ArrayList<>();
        List<AttendanceImportErrorRow> errorRows = new ArrayList<>(errors);
        for (int i = 0; i < items.size(); i++) {
            AttendanceUpsertItem item = items.get(i);
            try {
                resolve(item, ym, employees);
                validRows.add(item);
            } catch (AppException e) {
                errorRows.add(errorRow(numbers.get(i), item, e));
            }
        }
        return new AttendanceImportPreviewResponse(validRows, errorRows, validRows.size(), errorRows.size());
    }

    // số dòng báo lỗi: lấy số dòng gốc FE gửi kèm (số dòng Excel đã trả ở preview),
    // dòng nào không gửi thì đánh số theo danh sách gửi lên (1..N)
    private List<Integer> rowNumbers(List<AttendanceUpsertItem> rows) {
        List<Integer> numbers = new ArrayList<>();
        for (int i = 0; i < rows.size(); i++) {
            AttendanceUpsertItem item = rows.get(i);
            numbers.add(item == null || item.rowNumber() == null ? i + 1 : item.rowNumber());
        }
        return numbers;
    }

    private AttendanceImportErrorRow errorRow(int number, AttendanceUpsertItem item, AppException e) {
        return new AttendanceImportErrorRow(number,
                item == null ? null : item.employeeCode(),
                item == null ? null : item.workDate(),
                e.getMessage());
    }

    // gom mã NV của cả lô rồi load 1 lần, tránh query từng dòng
    private Map<String, Employee> employeesByCode(List<AttendanceUpsertItem> items) {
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

    private AttendanceTableResponse buildTable(YearMonth ym) {
        LocalDate start = ym.atDay(1);
        LocalDate end = ym.atEndOfMonth();
        List<Employee> employees = employeeRepository.findByIsDeletedFalseOrderByCodeAsc();
        Map<String, Attendance> records = attendanceRepository.findByWorkDateBetween(start, end).stream()
                .collect(Collectors.toMap(
                        a -> a.getEmployee().getId() + "|" + a.getWorkDate(),
                        Function.identity(),
                        (a, b) -> a));
        List<AttendanceRowResponse> rows = new ArrayList<>();
        List<String> warnings = new ArrayList<>();
        for (Employee emp : employees) {
            List<AttendanceCellResponse> cells = new ArrayList<>();
            // contract với UC19 (PayrollService): totalWork là tổng công theo ô nhập để hiển thị;
            // lương tính theo trạng thái — ngày LEAVE cộng nguyên 1 công, ABSENT 0, còn lại theo ô nhập
            BigDecimal totalWork = BigDecimal.ZERO;
            BigDecimal totalOt = BigDecimal.ZERO;
            long leaveDays = 0;
            long absentDays = 0;
            for (int d = 1; d <= ym.lengthOfMonth(); d++) {
                LocalDate date = ym.atDay(d);
                Attendance a = records.get(emp.getId() + "|" + date);
                if (a == null) {
                    absentDays++;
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
                            a.getStatus(), a.getCheckIn(), a.getCheckOut(),
                            a.getLateMinutes(), a.getEarlyLeaveMinutes()));
                }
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
        return new AttendanceTableResponse(ym.toString(), ym.lengthOfMonth(),
                payrollLockChecker.isLocked(ym.toString()), standardDaysOf(ym), rows, warnings);
    }

    int standardDaysOf(YearMonth ym) {
        return attendanceMonthRepository.findById(ym.toString())
                .map(AttendanceMonth::getStandardDays)
                .orElse(DEFAULT_STANDARD_DAYS);
    }

    private record ResolvedItem(Employee employee, LocalDate workDate, BigDecimal workAmount,
            BigDecimal otHours, AttendanceStatus status) {
    }

    private ResolvedItem resolve(AttendanceUpsertItem item, YearMonth ym, Map<String, Employee> employeesByCode) {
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
        if (status == null) {
            status = workAmount.compareTo(BigDecimal.ZERO) == 0 ? AttendanceStatus.ABSENT : AttendanceStatus.PRESENT;
        }
        return new ResolvedItem(employee, item.workDate(), workAmount, otHours, status);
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

    private record RawRow(int rowNumber, String employeeCode, LocalDate workDate,
            BigDecimal workAmount, BigDecimal otHours, String status) {
    }

    private List<RawRow> readExcelRows(java.io.InputStream in) {
        return readExcel(in, (row, n) -> new RawRow(n,
                emptyToNull(cellString(row.getCell(0))),
                cellDate(row.getCell(2), n),
                cellDecimal(row.getCell(3), "Số công", n),
                cellDecimal(row.getCell(4), "Giờ OT", n),
                emptyToNull(cellString(row.getCell(5)))));
    }

    // csv/txt: 6 cột y như template excel,
    // tab, chấm phẩy hay phẩy thì nhìn dòng đầu là biết
    private List<RawRow> readTextRows(java.io.InputStream in) {
        return readText(in, (cols, n) -> {
            String dateText = col(cols, 2);
            String workText = col(cols, 3);
            String otText = col(cols, 4);
            return new RawRow(n,
                    emptyToNull(col(cols, 0)),
                    dateText.isBlank() ? null : parseDate(dateText, n),
                    workText.isBlank() ? null : parseDecimal(workText, "Số công", n),
                    otText.isBlank() ? null : parseDecimal(otText, "Giờ OT", n),
                    emptyToNull(col(cols, 5)));
        });
    }

    private BigDecimal orZero(BigDecimal value) {
        return value == null ? BigDecimal.ZERO : value;
    }
}
