package com.smallbizmanager.backend.service;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.time.DayOfWeek;
import java.time.LocalDate;
import java.util.List;
import java.util.Optional;
import java.util.Set;

import org.apache.poi.hssf.usermodel.HSSFWorkbook;
import org.apache.poi.ss.usermodel.Row;
import org.apache.poi.ss.usermodel.Sheet;
import org.apache.poi.ss.usermodel.Workbook;
import org.apache.poi.xssf.usermodel.XSSFWorkbook;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.http.HttpStatus;
import org.springframework.mock.web.MockMultipartFile;

import com.smallbizmanager.backend.dto.request.AttendanceImportConfirmRequest;
import com.smallbizmanager.backend.dto.request.AttendanceUpsertItem;
import com.smallbizmanager.backend.dto.response.AttendanceImportPreviewResponse;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.AttendanceRepository;
import com.smallbizmanager.backend.repository.EmployeeRepository;

@ExtendWith(MockitoExtension.class)
class AttendanceImportServiceTest {

    @Mock
    AttendanceRepository attendanceRepository;
    @Mock
    EmployeeRepository employeeRepository;
    @Mock
    PayrollLockChecker payrollLockChecker;
    @Mock
    AttendanceCalendarService attendanceCalendarService;

    AttendanceImportService attendanceImportService;

    @BeforeEach
    void setUp() {
        AttendanceService attendanceService = new AttendanceService(attendanceRepository, employeeRepository,
                payrollLockChecker, attendanceCalendarService);
        attendanceImportService = new AttendanceImportService(employeeRepository, attendanceService,
                attendanceCalendarService);
    }

    private void mockCalendar() {
        when(attendanceCalendarService.monthCalendar(any())).thenReturn(
                new AttendanceCalendarService.MonthCalendar(26, Set.of(DayOfWeek.SUNDAY), List.of()));
    }

    private Employee employee() {
        Employee e = new Employee();
        e.setId(1L);
        e.setCode("NV-00001");
        e.setFullName("Nguyen Van A");
        return e;
    }

    private void row(Sheet sheet, int idx, String code, String date, double work, double ot, String status) {
        Row r = sheet.createRow(idx);
        r.createCell(0).setCellValue(code);
        r.createCell(2).setCellValue(date);
        r.createCell(3).setCellValue(work);
        r.createCell(4).setCellValue(ot);
        if (status != null) {
            r.createCell(5).setCellValue(status);
        }
    }

    // ---------- file mẫu ----------

    @Test
    void buildTemplate_moiNvMoiNgay1Dong() throws Exception {
        when(employeeRepository.findByIsDeletedFalseOrderByCodeAsc()).thenReturn(List.of(employee()));
        mockCalendar();
        byte[] content = attendanceImportService.buildTemplate("2026-09");
        try (Workbook wb = new XSSFWorkbook(new ByteArrayInputStream(content))) {
            // 1 dòng tiêu đề + 30 ngày
            assertEquals(31, wb.getSheetAt(0).getPhysicalNumberOfRows());
            Sheet sheet = wb.getSheetAt(0);
            // thứ 3 (1/9) để sẵn 1 công + PRESENT; Chủ nhật (6/9) để 0 công, trạng thái trống
            assertEquals(1.0, sheet.getRow(1).getCell(3).getNumericCellValue());
            assertEquals("PRESENT", sheet.getRow(1).getCell(5).getStringCellValue());
            assertEquals(0.0, sheet.getRow(6).getCell(3).getNumericCellValue());
            assertNull(sheet.getRow(6).getCell(5));
        }
    }

    // ---------- đọc file ----------

    @Test
    void previewImport_saiDinhDangFile_baoLoi() {
        MockMultipartFile file = new MockMultipartFile("file", "chamcong.pdf",
                "application/pdf", "hello".getBytes());
        AppException e = assertThrows(AppException.class,
                () -> attendanceImportService.previewImport("2026-09", file));
        assertEquals("INVALID_FILE_FORMAT", e.getCode());
        assertEquals("Vui lòng upload file Excel (.xlsx, .xls) hoặc CSV (.csv, .txt)", e.getMessage());
    }

    @Test
    void previewImport_fileCsvPhanCachChamPhay_ok() {
        String csv = """
                Mã NV;Họ tên;Ngày (yyyy-MM-dd);Số công (0-1);Giờ OT;Trạng thái
                NV-00001;Nguyen Van A;2026-09-05;1;1.5;PRESENT
                NV-XXX;Ai Do;2026-09-06;1;0;
                NV-00001;Nguyen Van A;2026-09-07;2;0;

                """;
        MockMultipartFile file = new MockMultipartFile("file", "chamcong.csv", "text/csv",
                csv.getBytes(StandardCharsets.UTF_8));
        when(employeeRepository.findByCodeInAndIsDeletedFalse(any())).thenReturn(List.of(employee()));
        AttendanceImportPreviewResponse preview = attendanceImportService.previewImport("2026-09", file);
        assertEquals(1, preview.validCount());
        assertEquals(2, preview.errorCount());
        assertEquals(0, new BigDecimal("1.5").compareTo(preview.validRows().get(0).otHours()));
    }

    @Test
    void previewImport_fileTxtTabCoBom_ok() {
        String txt = "\uFEFFMã NV\tHọ tên\tNgày\tSố công\tGiờ OT\tTrạng thái\n"
                + "NV-00001\tNguyen Van A\t15/09/2026\t0.5\t2\tPRESENT\n";
        MockMultipartFile file = new MockMultipartFile("file", "maychamcong.txt", "text/plain",
                txt.getBytes(StandardCharsets.UTF_8));
        when(employeeRepository.findByCodeInAndIsDeletedFalse(any())).thenReturn(List.of(employee()));
        AttendanceImportPreviewResponse preview = attendanceImportService.previewImport("2026-09", file);
        assertEquals(1, preview.validCount());
        assertEquals(0, preview.errorCount());
        assertEquals(LocalDate.of(2026, 9, 15), preview.validRows().get(0).workDate());
        assertEquals(0, new BigDecimal("0.5").compareTo(preview.validRows().get(0).workAmount()));
    }

    @Test
    void previewImport_fileCsvRong_baoLoi() {
        MockMultipartFile file = new MockMultipartFile("file", "rong.csv", "text/csv", new byte[0]);
        AppException e = assertThrows(AppException.class,
                () -> attendanceImportService.previewImport("2026-09", file));
        assertEquals("EMPTY_FILE", e.getCode());
    }

    @Test
    void previewImport_dongLoiMaNv_hienThiDongLoi() throws Exception {
        try (XSSFWorkbook wb = new XSSFWorkbook(); ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            Sheet sheet = wb.createSheet("ChamCong");
            Row header = sheet.createRow(0);
            for (int i = 0; i < 6; i++) {
                header.createCell(i).setCellValue("H" + i);
            }
            Row row = sheet.createRow(1);
            row.createCell(0).setCellValue("NV-KHONG-TON-TAI");
            row.createCell(2).setCellValue("2026-09-01");
            row.createCell(3).setCellValue(1);
            row.createCell(4).setCellValue(0);
            wb.write(out);
            MockMultipartFile file = new MockMultipartFile("file", "chamcong.xlsx",
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", out.toByteArray());
            when(employeeRepository.findByCodeInAndIsDeletedFalse(any())).thenReturn(List.of());
            AttendanceImportPreviewResponse preview = attendanceImportService.previewImport("2026-09", file);
            assertEquals(0, preview.validCount());
            assertEquals(1, preview.errorCount());
            assertTrue(preview.errorRows().get(0).message().contains("không tồn tại"));
        }
    }

    @Test
    void previewImport_fileXlsCu_tronDongDungSai() throws Exception {
        try (HSSFWorkbook wb = new HSSFWorkbook(); ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            Sheet sheet = wb.createSheet("ChamCong");
            Row header = sheet.createRow(0);
            for (int i = 0; i < 6; i++) {
                header.createCell(i).setCellValue("H" + i);
            }
            // dòng 2: hợp lệ
            row(sheet, 1, "NV-00001", "2026-09-05", 1, 1.5, "PRESENT");
            // dòng 3: mã NV lạ
            row(sheet, 2, "NV-XXX", "2026-09-06", 1, 0, null);
            // dòng 4: công vượt 1
            row(sheet, 3, "NV-00001", "2026-09-07", 2, 0, null);
            // dòng 5: ngày dd/MM/yyyy + ô công/OT trống (mặc định 1/0)
            Row r5 = sheet.createRow(4);
            r5.createCell(0).setCellValue("NV-00001");
            r5.createCell(2).setCellValue("15/09/2026");
            // dòng 6: trạng thái sai
            row(sheet, 5, "NV-00001", "2026-09-08", 1, 0, "XYZ");
            // dòng 7: ngày khác tháng
            row(sheet, 6, "NV-00001", "2026-10-01", 1, 0, null);
            // dòng 8: trống hoàn toàn (bỏ qua)
            sheet.createRow(7);
            // tạo sẵn property set để POI không log WARN khi ghi file .xls mới
            wb.createInformationProperties();
            wb.write(out);
            MockMultipartFile file = new MockMultipartFile("file", "chamcong.xls",
                    "application/vnd.ms-excel", out.toByteArray());
            when(employeeRepository.findByCodeInAndIsDeletedFalse(any())).thenReturn(List.of(employee()));
            AttendanceImportPreviewResponse preview = attendanceImportService.previewImport("2026-09", file);
            assertEquals(2, preview.validCount());
            assertEquals(4, preview.errorCount());
            assertTrue(preview.errorRows().stream().anyMatch(r -> r.rowNumber() == 3));
            assertTrue(preview.errorRows().stream().anyMatch(r -> r.rowNumber() == 4));
            assertTrue(preview.errorRows().stream().anyMatch(r -> r.rowNumber() == 6));
            assertTrue(preview.errorRows().stream().anyMatch(r -> r.rowNumber() == 7));
        }
    }

    // ---------- xác nhận lưu ----------

    @Test
    void confirmImport_thangDaCoLuongDuyet_baoLoi() {
        when(payrollLockChecker.isLocked("2026-09")).thenReturn(true);
        when(employeeRepository.findByCodeInAndIsDeletedFalse(any())).thenReturn(List.of(employee()));
        AppException e = assertThrows(AppException.class, () -> attendanceImportService.confirmImport(
                new AttendanceImportConfirmRequest("2026-09", List.of(
                        new AttendanceUpsertItem("NV-00001", LocalDate.of(2026, 9, 1),
                                BigDecimal.ONE, BigDecimal.ZERO, null)))));
        assertEquals("PAYROLL_LOCKED", e.getCode());
        assertEquals(HttpStatus.CONFLICT, e.getStatus());
    }

    @Test
    void confirmImport_hangLoat_loaiBoDongLoi() {
        Employee emp = employee();
        when(employeeRepository.findByCodeInAndIsDeletedFalse(any())).thenReturn(List.of(emp));
        when(attendanceRepository.findByEmployeeIdAndWorkDate(any(), any())).thenReturn(Optional.empty());
        mockCalendar();
        AttendanceImportConfirmRequest req = new AttendanceImportConfirmRequest("2026-09", List.of(
                new AttendanceUpsertItem("NV-00001", LocalDate.of(2026, 9, 1),
                        BigDecimal.ONE, BigDecimal.ZERO, null),
                new AttendanceUpsertItem("NV-XXX", LocalDate.of(2026, 9, 2),
                        BigDecimal.ONE, BigDecimal.ZERO, null)));
        var result = attendanceImportService.confirmImport(req);
        assertEquals(1, result.importedCount());
        assertEquals(1, result.skippedCount());
    }

    @Test
    void confirmImport_danhSachRong_baoLoi() {
        AppException e = assertThrows(AppException.class, () -> attendanceImportService.confirmImport(
                new AttendanceImportConfirmRequest("2026-09", List.of())));
        assertEquals("EMPTY_ITEMS", e.getCode());
    }

    @Test
    void confirmImport_giuSoDongGocCuaFe() {
        when(employeeRepository.findByCodeInAndIsDeletedFalse(any())).thenReturn(List.of(employee()));
        when(attendanceRepository.findByEmployeeIdAndWorkDate(any(), any())).thenReturn(Optional.empty());
        mockCalendar();
        AttendanceImportConfirmRequest req = new AttendanceImportConfirmRequest("2026-09", List.of(
                new AttendanceUpsertItem("NV-00001", LocalDate.of(2026, 9, 5),
                        BigDecimal.ONE, BigDecimal.ZERO, null, 42),
                new AttendanceUpsertItem("NV-XXX", LocalDate.of(2026, 9, 6),
                        BigDecimal.ONE, BigDecimal.ZERO, null, 43)));
        var result = attendanceImportService.confirmImport(req);
        assertEquals(1, result.importedCount());
        assertEquals(1, result.skippedCount());
        // lỗi phải giữ số dòng gốc FE gửi lên (43), không đánh lại 1..N
        assertEquals(43, result.errors().get(0).rowNumber());
    }

    // Đợt 3 nhập sản phẩm nâng giới hạn tải lên chung của Spring lên 10 MB; file chấm công vẫn tối đa 1 MB như trước,
    // vì POI đọc cả workbook vào bộ nhớ
    @Test
    void previewImport_fileQua1MB_baoLoi() {
        MockMultipartFile file = new MockMultipartFile("file", "chamcong.xlsx", null, new byte[1024 * 1024 + 1]);
        AppException e = assertThrows(AppException.class,
                () -> attendanceImportService.previewImport("2026-09", file));
        assertEquals("FILE_TOO_LARGE", e.getCode());
        assertEquals("File chấm công tối đa 1 MB. File lớn hơn vui lòng tách theo tháng hoặc theo nhóm nhân viên",
                e.getMessage());
    }
}
