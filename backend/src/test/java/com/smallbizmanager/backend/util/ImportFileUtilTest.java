package com.smallbizmanager.backend.util;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.Arrays;
import java.util.List;

import org.apache.poi.ss.usermodel.Cell;
import org.apache.poi.ss.usermodel.CellStyle;
import org.apache.poi.ss.usermodel.Row;
import org.apache.poi.xssf.usermodel.XSSFWorkbook;
import org.junit.jupiter.api.Test;

import com.smallbizmanager.backend.exception.AppException;

// Các hàm đọc file thêm cho nhập sản phẩm (spec 2026-11-27-product-import §5.2); hàm cũ của chấm công không đổi.
class ImportFileUtilTest {

    @Test
    void pointIsDecimal_chiKhiFileCoOChiDocDuocLaChamThapPhan() {
        assertTrue(ImportFileUtil.pointIsDecimal(List.of("2.125", "12.5", "")));
        assertTrue(ImportFileUtil.pointIsDecimal(List.of("2.125", "0.125")));
        assertTrue(ImportFileUtil.pointIsDecimal(List.of("1,234.5")));
        // một ô kiểu Việt Nam là đủ để giữ cách đọc Việt Nam
        assertFalse(ImportFileUtil.pointIsDecimal(List.of("12.5", "12,5")));
        assertFalse(ImportFileUtil.pointIsDecimal(List.of("12.5", "1.200.000")));
        assertFalse(ImportFileUtil.pointIsDecimal(List.of("12.5", "1.234,5")));
        // không ô nào phân định được: "2.125", "1,500", "7000" đọc được cả hai cách
        assertFalse(ImportFileUtil.pointIsDecimal(List.of("2.125", "1,500", "7000")));
    }

    @Test
    void parseAmount_fileChamThapPhan_motNhomBaSoLaSoLe() {
        assertEquals(new BigDecimal("2.125"), ImportFileUtil.parseAmount("2.125", "Tồn", 2, true));
        assertEquals(new BigDecimal("2125"), ImportFileUtil.parseAmount("2.125", "Tồn", 2, false));
        // phẩy hàng nghìn vẫn là hàng nghìn
        assertEquals(new BigDecimal("1500"), ImportFileUtil.parseAmount("1,500", "Giá", 2, true));
        assertEquals(new BigDecimal("1234.5"), ImportFileUtil.parseAmount("1,234.5", "Giá", 2, true));
    }

    @Test
    void parseAmount_docCachGhiTienVietNam() {
        assertEquals(new BigDecimal("1200000"), ImportFileUtil.parseAmount("1.200.000", "Giá", 2));
        assertEquals(new BigDecimal("1200000"), ImportFileUtil.parseAmount("1,200,000", "Giá", 2));
        assertEquals(new BigDecimal("120000"), ImportFileUtil.parseAmount("120.000đ", "Giá", 2));
        assertEquals(new BigDecimal("120000"), ImportFileUtil.parseAmount("120000 VND", "Giá", 2));
        assertEquals(new BigDecimal("12500.5"), ImportFileUtil.parseAmount("12.500,5", "Giá", 2));
        assertEquals(new BigDecimal("12500.5"), ImportFileUtil.parseAmount("12,500.5", "Giá", 2));
        assertEquals(new BigDecimal("2.5"), ImportFileUtil.parseAmount("2,5", "Giá", 2));
        assertEquals(new BigDecimal("1500"), ImportFileUtil.parseAmount("1.500", "Giá", 2));
        assertNull(ImportFileUtil.parseAmount("  ", "Giá", 2));
    }

    @Test
    void parseAmount_phanNguyenLa0_laSoThapPhanKhongPhaiHangNghin() {
        // Excel xuất CSV ô 0,125 kg thành "0.125" hoặc "0,125"; không ai viết 125 là "0.125"
        assertEquals(new BigDecimal("0.125"), ImportFileUtil.parseAmount("0.125", "Tồn tối thiểu", 2));
        assertEquals(new BigDecimal("0.125"), ImportFileUtil.parseAmount("0,125", "Tồn tối thiểu", 2));
        assertEquals(new BigDecimal("-0.250"), ImportFileUtil.parseAmount("-0,250", "Tồn tối thiểu", 2));
        assertEquals(new BigDecimal("1500"), ImportFileUtil.parseAmount("1.500", "Giá", 2));  // quy tắc cũ giữ nguyên
    }

    @Test
    void parseAmount_chuDongVaSoKhongKieuKeToan() {
        assertEquals(new BigDecimal("120000"), ImportFileUtil.parseAmount("120.000 đồng", "Giá", 2));
        assertEquals(new BigDecimal("120000"), ImportFileUtil.parseAmount("120.000 Đồng", "Giá", 2));
        assertEquals(new BigDecimal("45000"), ImportFileUtil.parseAmount("45000 dong", "Giá", 2));
        // Excel định dạng Kế toán hiện số 0 là "-" (xuất CSV ra " -   ")
        assertEquals(BigDecimal.ZERO, ImportFileUtil.parseAmount("-", "Tồn tối thiểu", 2));
        assertEquals(BigDecimal.ZERO, ImportFileUtil.parseAmount(" -   ", "Tồn tối thiểu", 2));
        assertEquals(BigDecimal.ZERO, ImportFileUtil.parseAmount(" - đ", "Giá", 2));
    }

    @Test
    void parseAmount_chuKhongPhaiSo_baoDongVaTenCot() {
        AppException e = assertThrows(AppException.class, () -> ImportFileUtil.parseAmount("liên hệ", "Giá bán", 7));
        assertEquals("INVALID_NUMBER", e.getCode());
        assertEquals("Dòng 7: Giá bán không phải số", e.getMessage());
    }

    @Test
    void cellValue_congThucPhanTramSoLon() throws Exception {
        try (XSSFWorkbook wb = new XSSFWorkbook()) {
            Row row = wb.createSheet().createRow(0);
            row.createCell(0).setCellValue(4000);
            row.createCell(1).setCellFormula("A1*1.5");
            Cell percent = row.createCell(2);
            CellStyle style = wb.createCellStyle();
            style.setDataFormat(wb.createDataFormat().getFormat("0%"));
            percent.setCellStyle(style);
            percent.setCellValue(0.08);
            row.createCell(3).setCellValue(8934563123456d);
            row.createCell(4).setCellValue("  Nước suối ");
            wb.getCreationHelper().createFormulaEvaluator().evaluateAll();

            assertEquals("4000", ImportFileUtil.cellValue(row.getCell(0)));
            assertEquals("6000", ImportFileUtil.cellValue(row.getCell(1)));
            assertEquals("8", ImportFileUtil.cellValue(row.getCell(2)));
            assertEquals("8934563123456", ImportFileUtil.cellValue(row.getCell(3)));
            assertEquals("Nước suối", ImportFileUtil.cellValue(row.getCell(4)));
            assertEquals("", ImportFileUtil.cellValue(row.getCell(9)));
        }
    }

    @Test
    void decodeText_nhanUtf8VaUtf16CoBom_chuanHoaNfc() {
        byte[] utf8Bom = concat(new byte[] { (byte) 0xEF, (byte) 0xBB, (byte) 0xBF },
                "Tên hàng".getBytes(StandardCharsets.UTF_8));
        assertEquals("Tên hàng", ImportFileUtil.decodeText(utf8Bom));

        byte[] utf16 = concat(new byte[] { (byte) 0xFF, (byte) 0xFE }, "Nước suối".getBytes(StandardCharsets.UTF_16LE));
        assertEquals("Nước suối", ImportFileUtil.decodeText(utf16));

        String nfd = Normalizer.normalize("Nước suối", Normalizer.Form.NFD);
        assertEquals("Nước suối", ImportFileUtil.decodeText(nfd.getBytes(StandardCharsets.UTF_8)));
    }

    @Test
    void decodeText_khongPhaiUtf8_baoLuuLaiUtf8() {
        // 0xE6 mở đầu chuỗi 3 byte nhưng byte sau không phải byte nối: không hợp lệ trong UTF-8 (như file ANSI tiếng Việt)
        byte[] ansi = { 0x4E, (byte) 0xE6, 0x6F };
        AppException e = assertThrows(AppException.class, () -> ImportFileUtil.decodeText(ansi));
        assertEquals("INVALID_ENCODING", e.getCode());
        assertEquals("File CSV/TXT không phải UTF-8. Trong Excel chọn Lưu thành → \"CSV UTF-8\" rồi tải lên lại",
                e.getMessage());
    }

    @Test
    void splitDelimited_giuDauPhanCachTrongNgoacKep() {
        assertEquals(List.of("Bánh quy, bơ", "hộp", "25000"),
                ImportFileUtil.splitDelimited("\"Bánh quy, bơ\",hộp,25000", ','));
        assertEquals(List.of("Kẹo \"dẻo\"", "gói", ""),
                ImportFileUtil.splitDelimited("\"Kẹo \"\"dẻo\"\"\";gói;", ';'));
        assertEquals(List.of("a", "b"), ImportFileUtil.splitDelimited(" a \t b ", '\t'));
    }

    private static byte[] concat(byte[] a, byte[] b) {
        byte[] out = Arrays.copyOf(a, a.length + b.length);
        System.arraycopy(b, 0, out, a.length, b.length);
        return out;
    }
}
