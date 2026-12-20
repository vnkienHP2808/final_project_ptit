package com.smallbizmanager.backend.service;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.YearMonth;
import java.util.ArrayList;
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
import org.springframework.web.multipart.MultipartFile;

import com.smallbizmanager.backend.dto.request.AttendanceImportConfirmRequest;
import com.smallbizmanager.backend.dto.request.AttendanceUpsertItem;
import com.smallbizmanager.backend.dto.response.AttendanceHolidayResponse;
import com.smallbizmanager.backend.dto.response.AttendanceImportErrorRow;
import com.smallbizmanager.backend.dto.response.AttendanceImportPreviewResponse;
import com.smallbizmanager.backend.dto.response.AttendanceImportResultResponse;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.enums.AttendanceStatus;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.util.MonthUtil;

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

// UC17: nhập bảng công từ Excel/CSV — tạo file mẫu, đọc file, preview và xác
// nhận lưu. Phần validate/lưu dòng dùng chung logic với nhập tay ở AttendanceService.
@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class AttendanceImportService {

    // POI đọc cả workbook vào bộ nhớ. Trước đây giới hạn mặc định 1 MB của Spring chặn hộ; Đợt 3 nhập sản phẩm nâng
    // giới hạn chung lên 10 MB nên file chấm công tự kiểm.
    static final long MAX_IMPORT_BYTES = 1024L * 1024;

    EmployeeRepository employeeRepository;
    AttendanceService attendanceService;
    AttendanceCalendarService attendanceCalendarService;

    // file excel mẫu: mỗi NV mỗi ngày 1 dòng; ngày làm việc để sẵn 1 công,
    // ngày nghỉ hằng tuần / ngày lễ để 0 công + trạng thái trống (nhập công
    // vào ngày đó nghĩa là làm thêm, quy đổi 8 giờ/công khi hiển thị)
    @Transactional(readOnly = true)
    public byte[] buildTemplate(String month) {
        YearMonth ym = MonthUtil.parseMonth(month);
        List<Employee> employees = employeeRepository.findByIsDeletedFalseOrderByCodeAsc();
        AttendanceCalendarService.MonthCalendar calendar = attendanceCalendarService.monthCalendar(ym);
        Set<LocalDate> holidayDates = calendar.holidays().stream()
                .map(AttendanceHolidayResponse::date)
                .collect(Collectors.toSet());
        try (Workbook wb = new XSSFWorkbook(); ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            Sheet sheet = wb.createSheet("ChamCong-" + ym);
            String[] headers = { "Mã NV", "Họ tên", "Ngày (yyyy-MM-dd)", "Số công (0-1)", "Giờ OT",
                    "Trạng thái" };
            Row header = sheet.createRow(0);
            for (int i = 0; i < headers.length; i++) {
                header.createCell(i).setCellValue(headers[i]);
            }
            int r = 1;
            for (Employee emp : employees) {
                for (int d = 1; d <= ym.lengthOfMonth(); d++) {
                    LocalDate date = ym.atDay(d);
                    boolean nonWorkingDay = calendar.weeklyRestDays().contains(date.getDayOfWeek())
                            || holidayDates.contains(date);
                    Row row = sheet.createRow(r++);
                    row.createCell(0).setCellValue(emp.getCode());
                    row.createCell(1).setCellValue(emp.getFullName());
                    row.createCell(2).setCellValue(date.toString());
                    row.createCell(3).setCellValue(nonWorkingDay ? 0 : 1);
                    row.createCell(4).setCellValue(0);
                    if (!nonWorkingDay) {
                        row.createCell(5).setCellValue(AttendanceStatus.PRESENT.name());
                    }
                }
            }
            for (int i = 0; i < headers.length; i++) {
                sheet.autoSizeColumn(i);
            }
            wb.write(out);
            return out.toByteArray();
        } catch (IOException e) {
            throw new AppException("TEMPLATE_FAILED", "Không tạo được file Excel mẫu",
                    HttpStatus.INTERNAL_SERVER_ERROR);
        }
    }

    // đọc file rồi trả preview, chưa ghi db
    @Transactional(readOnly = true)
    public AttendanceImportPreviewResponse previewImport(String month, MultipartFile file) {
        YearMonth ym = MonthUtil.parseMonth(month);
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

    // bấm xác nhận: dòng nào hợp lệ thì lưu, dòng lỗi trả về để sửa
    @Transactional
    public AttendanceImportResultResponse confirmImport(AttendanceImportConfirmRequest request) {
        YearMonth ym = MonthUtil.parseMonth(request.month());
        if (request.rows() == null || request.rows().isEmpty()) {
            throw new AppException("EMPTY_ITEMS",
                    "Danh sách dòng hợp lệ không được để trống", HttpStatus.BAD_REQUEST);
        }
        Map<String, Employee> employees = attendanceService.employeesByCode(request.rows());
        List<Integer> numbers = rowNumbers(request.rows());
        // validate từng dòng trước, dòng lỗi gom lại để trả về chứ không rollback dòng đúng
        List<AttendanceImportErrorRow> errors = new ArrayList<>();
        List<AttendanceService.ResolvedItem> validRows = new ArrayList<>();
        for (int i = 0; i < request.rows().size(); i++) {
            AttendanceUpsertItem item = request.rows().get(i);
            try {
                validRows.add(attendanceService.resolveItem(item, ym, employees));
            } catch (AppException e) {
                errors.add(errorRow(numbers.get(i), item, e));
            }
        }
        int imported = 0;
        if (!validRows.isEmpty()) {
            // input đã hợp lệ mới thấy khóa lương; không có dòng nào lưu được thì chỉ trả lỗi dòng
            attendanceService.requireEditable(ym);
            // dùng chung cách xử lý ngày nghỉ tuần/lễ với nhập tay (xoá ô trống, OT-only)
            attendanceService.saveAll(validRows, ym);
            imported = validRows.size();
        }
        return new AttendanceImportResultResponse(imported, errors.size(), errors);
    }

    private List<RawRow> readUpload(MultipartFile file, ImportFormat format, String emptyMessage) {
        if (file.getSize() > MAX_IMPORT_BYTES) {
            throw new AppException("FILE_TOO_LARGE",
                    "File chấm công tối đa 1 MB. File lớn hơn vui lòng tách theo tháng hoặc theo nhóm nhân viên",
                    HttpStatus.BAD_REQUEST);
        }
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
        Map<String, Employee> employees = attendanceService.employeesByCode(items);
        List<AttendanceUpsertItem> validRows = new ArrayList<>();
        List<AttendanceImportErrorRow> errorRows = new ArrayList<>(errors);
        for (int i = 0; i < items.size(); i++) {
            AttendanceUpsertItem item = items.get(i);
            try {
                attendanceService.resolveItem(item, ym, employees);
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

    // csv/txt: 6 cột y như template excel, tab, chấm phẩy hay phẩy thì nhìn dòng đầu là biết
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

    private enum ImportFormat {
        EXCEL, TEXT
    }
}
