package com.smallbizmanager.backend.service;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.YearMonth;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

import org.apache.poi.ss.usermodel.Cell;
import org.apache.poi.ss.usermodel.CellType;
import org.apache.poi.ss.usermodel.DateUtil;
import org.apache.poi.ss.usermodel.Row;
import org.apache.poi.ss.usermodel.Sheet;
import org.apache.poi.ss.usermodel.Workbook;
import org.apache.poi.ss.usermodel.WorkbookFactory;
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
import com.smallbizmanager.backend.entity.User;
import com.smallbizmanager.backend.enums.AttendanceStatus;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.AttendancePeriodRepository;
import com.smallbizmanager.backend.repository.AttendanceRepository;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.UserRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class AttendanceService {

    AttendanceRepository attendanceRepository;
    AttendancePeriodRepository attendancePeriodRepository;
    EmployeeRepository employeeRepository;
    UserRepository userRepository;

    // 1.4 + 5.1: load bảng chấm công của tháng đã chọn (kèm tổng công/OT/nghỉ)
    @Transactional(readOnly = true)
    public AttendanceTableResponse getTable(String month) {
        YearMonth ym = parseMonth(month);
        return buildTable(ym);
    }

    // 2.7-2.8: lưu chấm công nhập thủ công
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

    // 3.2: template Excel mẫu (1 dòng / NV / ngày, mặc định 1 công)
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

    // 3.4-3.5: parse + validate từng dòng, trả preview (chưa ghi DB)
    // Chấp nhận Excel (.xlsx, .xls) và text (csv/txt cùng layout cột) vì máy
    // chấm công thực tế thường xuất CSV/TXT chứ không xuất Excel
    @Transactional(readOnly = true)
    public AttendanceImportPreviewResponse previewImport(String month, MultipartFile file) {
        YearMonth ym = parseMonth(month);
        ImportFormat format = requireImportFile(file.getOriginalFilename(), file.isEmpty());
        List<AttendanceUpsertItem> validRows = new ArrayList<>();
        List<AttendanceImportErrorRow> errorRows = new ArrayList<>();
        List<RawRow> rawRows;
        try {
            rawRows = format == ImportFormat.EXCEL
                    ? readExcelRows(file.getInputStream())
                    : readTextRows(file.getInputStream());
        } catch (IOException e) {
            throw new AppException("INVALID_FILE_FORMAT",
                    "Không đọc được file, vui lòng kiểm tra lại", HttpStatus.BAD_REQUEST);
        }
        if (rawRows.isEmpty()) {
            throw new AppException("EMPTY_FILE", "File không có dữ liệu chấm công", HttpStatus.BAD_REQUEST);
        }
        for (RawRow raw : rawRows) {
            try {
                AttendanceUpsertItem item = toItem(raw);
                resolve(item, ym);
                validRows.add(item);
            } catch (AppException e) {
                errorRows.add(new AttendanceImportErrorRow(raw.rowNumber(), raw.employeeCode(), raw.workDate(), e.getMessage()));
            }
        }
        return new AttendanceImportPreviewResponse(validRows, errorRows, validRows.size(), errorRows.size());
    }

    // 3.6-3.8: xác nhận nhập — tạo bản ghi hợp lệ, báo cáo thành công/lỗi
    @Transactional
    public AttendanceImportResultResponse confirmImport(AttendanceImportConfirmRequest request) {
        YearMonth ym = parseMonth(request.month());
        requireNotFinalized(ym.toString());
        if (request.rows() == null || request.rows().isEmpty()) {
            throw new AppException("EMPTY_ITEMS", "Danh sách dòng hợp lệ không được để trống", HttpStatus.BAD_REQUEST);
        }
        int imported = 0;
        List<AttendanceImportErrorRow> errors = new ArrayList<>();
        int i = 0;
        for (AttendanceUpsertItem item : request.rows()) {
            i++;
            try {
                upsert(resolve(item, ym));
                imported++;
            } catch (AppException e) {
                errors.add(new AttendanceImportErrorRow(i, item.employeeCode(), item.workDate(), e.getMessage()));
            }
        }
        return new AttendanceImportResultResponse(imported, errors.size(), errors);
    }

    // 5.3-5.5: chốt công — khóa bảng công tháng đó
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

    // 5.3.1: mở khóa để sửa (chỉ quản trị viên — chặn ở controller)
    @Transactional
    public void unlockMonth(String month) {
        YearMonth ym = parseMonth(month);
        AttendancePeriod period = attendancePeriodRepository.findById(ym.toString()).orElse(null);
        if (period == null || !period.isFinalized()) {
            throw new AppException("ATTENDANCE_NOT_FINALIZED",
                    "Bảng công tháng %s chưa chốt".formatted(ym), HttpStatus.CONFLICT);
        }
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
                    cells.add(new AttendanceCellResponse(date, a.getWorkAmount(), a.getOtHours(), a.getStatus()));
                }
            }
            // 4.1.1: cảnh báo tổng công vượt số ngày trong tháng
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
            BigDecimal otHours, AttendanceStatus status, java.time.LocalTime checkIn, java.time.LocalTime checkOut) {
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
        AttendanceStatus status = parseStatus(item.status());
        if (status == null) {
            status = workAmount.compareTo(BigDecimal.ZERO) == 0 ? AttendanceStatus.ABSENT : AttendanceStatus.PRESENT;
        }
        return new ResolvedItem(employee, item.workDate(), workAmount, otHours, status, item.checkIn(), item.checkOut());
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
        attendance.setCheckIn(r.checkIn());
        attendance.setCheckOut(r.checkOut());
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

    // Job quét inbox dùng chung: tự nhận kỳ công từ tên file
    // (ví dụ maychamcong_2026-09.csv), đọc + nhập, không ném lỗi file
    // để watcher chuyển file sang thư mục lỗi kèm lý do
    @Transactional
    public AttendanceAutoImportResponse importFile(String filename, InputStream in) {
        YearMonth ym;
        try {
            ym = extractMonthFromFilename(filename);
        } catch (AppException e) {
            return new AttendanceAutoImportResponse(filename, null, 0, 0, "FAILED", e.getMessage());
        }
        List<RawRow> rawRows;
        try {
            ImportFormat format = requireImportFile(filename, false);
            rawRows = format == ImportFormat.EXCEL ? readExcelRows(in) : readTextRows(in);
        } catch (AppException e) {
            return new AttendanceAutoImportResponse(filename, ym.toString(), 0, 0, "FAILED", e.getMessage());
        }
        if (rawRows.isEmpty()) {
            return new AttendanceAutoImportResponse(filename, ym.toString(), 0, 0,
                    "FAILED", "File không có dữ liệu chấm công");
        }
        if (isFinalized(ym.toString())) {
            return new AttendanceAutoImportResponse(filename, ym.toString(), 0, rawRows.size(),
                    "FAILED", "Bảng công tháng %s đã chốt".formatted(ym));
        }
        int imported = 0;
        List<AttendanceImportErrorRow> errors = new ArrayList<>();
        for (RawRow raw : rawRows) {
            try {
                upsert(resolve(toItem(raw), ym));
                imported++;
            } catch (AppException e) {
                errors.add(new AttendanceImportErrorRow(raw.rowNumber(), raw.employeeCode(),
                        raw.workDate(), e.getMessage()));
            }
        }
        String status = errors.isEmpty() ? "IMPORTED" : "PARTIAL";
        String message = errors.isEmpty()
                ? "Nhập %d dòng thành công".formatted(imported)
                : "Nhập %d dòng thành công, %d dòng lỗi".formatted(imported, errors.size());
        return new AttendanceAutoImportResponse(filename, ym.toString(), imported, errors.size(), status, message);
    }

    // Kỳ công nằm trong tên file máy chấm công nhả ra (ví dụ ZKT0_2026-09.csv)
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
            BigDecimal workAmount, BigDecimal otHours, String status) {
    }

    private List<RawRow> readExcelRows(InputStream in) {
        List<RawRow> rows = new ArrayList<>();
        try (Workbook wb = WorkbookFactory.create(in)) {
            Sheet sheet = wb.getSheetAt(0);
            for (int i = 1; i <= sheet.getLastRowNum(); i++) {
                Row row = sheet.getRow(i);
                if (row == null || isBlankRow(row)) {
                    continue;
                }
                int rowNumber = i + 1;
                String code = cellString(row.getCell(0));
                LocalDate date = cellDate(row.getCell(2), rowNumber);
                BigDecimal workAmount = cellDecimal(row.getCell(3), "Số công", rowNumber);
                BigDecimal otHours = cellDecimal(row.getCell(4), "Giờ OT", rowNumber);
                String status = cellString(row.getCell(5));
                rows.add(new RawRow(rowNumber,
                        code == null ? null : code.trim(),
                        date,
                        workAmount, otHours,
                        status == null || status.isBlank() ? null : status.trim()));
            }
        } catch (AppException e) {
            throw e;
        } catch (Exception e) {
            throw new AppException("INVALID_FILE_FORMAT",
                    "File Excel không đọc được, vui lòng kiểm tra lại", HttpStatus.BAD_REQUEST);
        }
        return rows;
    }

    private AttendanceUpsertItem toItem(RawRow raw) {
        return new AttendanceUpsertItem(raw.employeeCode(), raw.workDate(), raw.workAmount(),
                raw.otHours(), raw.status(), null, null);
    }

    // Máy chấm công xuất CSV/TXT: cùng layout 6 cột như template Excel,
    // phân cách bằng tab/chấm phẩy/phẩy (tự nhận diện ở dòng tiêu đề)
    private List<RawRow> readTextRows(InputStream in) {
        List<RawRow> rows = new ArrayList<>();
        try (java.io.BufferedReader br = new java.io.BufferedReader(
                new java.io.InputStreamReader(in, java.nio.charset.StandardCharsets.UTF_8))) {
            String header = br.readLine();
            if (header == null) {
                throw new AppException("EMPTY_FILE", "File không có dữ liệu chấm công", HttpStatus.BAD_REQUEST);
            }
            header = stripBom(header);
            char delimiter = detectDelimiter(header);
            String line;
            int rowNumber = 1;
            while ((line = br.readLine()) != null) {
                rowNumber++;
                if (line.isBlank()) {
                    continue;
                }
                String[] cols = line.split(java.util.regex.Pattern.quote(String.valueOf(delimiter)), -1);
                if (isBlankTextRow(cols)) {
                    continue;
                }
                String code = col(cols, 0);
                String dateText = col(cols, 2);
                LocalDate date = dateText.isBlank() ? null : parseTextDate(dateText, rowNumber);
                BigDecimal workAmount = col(cols, 3).isBlank() ? null
                        : parseTextDecimal(col(cols, 3), "Số công", rowNumber);
                BigDecimal otHours = col(cols, 4).isBlank() ? null
                        : parseTextDecimal(col(cols, 4), "Giờ OT", rowNumber);
                String status = col(cols, 5);
                rows.add(new RawRow(rowNumber,
                        code.isBlank() ? null : code.trim(),
                        date, workAmount, otHours,
                        status.isBlank() ? null : status.trim()));
            }
        } catch (AppException e) {
            throw e;
        } catch (Exception e) {
            throw new AppException("INVALID_FILE_FORMAT",
                    "Vui lòng upload file Excel (.xlsx, .xls) hoặc CSV (.csv, .txt)", HttpStatus.BAD_REQUEST);
        }
        return rows;
    }

    private String stripBom(String text) {
        return text.startsWith("\uFEFF") ? text.substring(1) : text;
    }

    private char detectDelimiter(String header) {
        int tabs = header.length() - header.replace("\t", "").length();
        int semis = header.length() - header.replace(";", "").length();
        int commas = header.length() - header.replace(",", "").length();
        if (tabs >= semis && tabs >= commas && tabs > 0) {
            return '\t';
        }
        if (semis >= commas && semis > 0) {
            return ';';
        }
        return ',';
    }

    private String col(String[] cols, int index) {
        return index < cols.length ? cols[index].trim() : "";
    }

    private boolean isBlankTextRow(String[] cols) {
        for (int i = 0; i <= 5; i++) {
            if (!col(cols, i).isBlank()) {
                return false;
            }
        }
        return true;
    }

    private LocalDate parseTextDate(String text, int rowNumber) {
        try {
            return LocalDate.parse(text);
        } catch (Exception e) {
            try {
                return LocalDate.parse(text,
                        java.time.format.DateTimeFormatter.ofPattern("dd/MM/yyyy"));
            } catch (Exception ex) {
                throw new AppException("INVALID_DATE",
                        "Dòng %d: ngày không hợp lệ (dùng yyyy-MM-dd)".formatted(rowNumber),
                        HttpStatus.BAD_REQUEST);
            }
        }
    }

    private BigDecimal parseTextDecimal(String text, String fieldName, int rowNumber) {
        try {
            return new BigDecimal(text.replace(",", "."));
        } catch (NumberFormatException e) {
            throw new AppException("INVALID_NUMBER",
                    "Dòng %d: %s không phải số".formatted(rowNumber, fieldName), HttpStatus.BAD_REQUEST);
        }
    }

    private boolean isBlankRow(Row row) {
        for (int c = 0; c <= 5; c++) {
            Cell cell = row.getCell(c);
            if (cell != null && cell.getCellType() != CellType.BLANK && !cellString(cell).isBlank()) {
                return false;
            }
        }
        return true;
    }

    private String cellString(Cell cell) {
        if (cell == null || cell.getCellType() == CellType.BLANK) {
            return "";
        }
        if (cell.getCellType() == CellType.NUMERIC) {
            if (DateUtil.isCellDateFormatted(cell)) {
                return cell.getLocalDateTimeCellValue().toLocalDate().toString();
            }
            double d = cell.getNumericCellValue();
            return d == Math.floor(d) ? String.valueOf((long) d) : String.valueOf(d);
        }
        return cell.toString().trim();
    }

    private LocalDate cellDate(Cell cell, int rowNumber) {
        if (cell == null || cell.getCellType() == CellType.BLANK || cellString(cell).isBlank()) {
            return null;
        }
        if (cell.getCellType() == CellType.NUMERIC && DateUtil.isCellDateFormatted(cell)) {
            return cell.getLocalDateTimeCellValue().toLocalDate();
        }
        String text = cellString(cell);
        try {
            return LocalDate.parse(text);
        } catch (Exception e) {
            try {
                return LocalDate.parse(text,
                        java.time.format.DateTimeFormatter.ofPattern("dd/MM/yyyy"));
            } catch (Exception ex) {
                throw new AppException("INVALID_DATE",
                        "Dòng %d: ngày không hợp lệ (dùng yyyy-MM-dd)".formatted(rowNumber),
                        HttpStatus.BAD_REQUEST);
            }
        }
    }

    private BigDecimal cellDecimal(Cell cell, String fieldName, int rowNumber) {
        if (cell == null || cell.getCellType() == CellType.BLANK || cellString(cell).isBlank()) {
            return null;
        }
        try {
            if (cell.getCellType() == CellType.NUMERIC && !DateUtil.isCellDateFormatted(cell)) {
                return BigDecimal.valueOf(cell.getNumericCellValue());
            }
            return new BigDecimal(cellString(cell).replace(",", "."));
        } catch (NumberFormatException e) {
            throw new AppException("INVALID_NUMBER",
                    "Dòng %d: %s không phải số".formatted(rowNumber, fieldName), HttpStatus.BAD_REQUEST);
        }
    }

    private BigDecimal orZero(BigDecimal value) {
        return value == null ? BigDecimal.ZERO : value;
    }
}
