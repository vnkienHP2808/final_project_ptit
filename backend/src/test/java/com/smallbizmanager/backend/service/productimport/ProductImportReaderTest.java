package com.smallbizmanager.backend.service.productimport;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Map;

import org.apache.poi.hssf.usermodel.HSSFWorkbook;
import org.apache.poi.ss.usermodel.Row;
import org.apache.poi.ss.usermodel.Sheet;
import org.apache.poi.ss.usermodel.Workbook;
import org.apache.poi.xssf.usermodel.XSSFCell;
import org.apache.poi.xssf.usermodel.XSSFWorkbook;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockMultipartFile;

import com.smallbizmanager.backend.dto.request.ProductDraft;
import com.smallbizmanager.backend.exception.AppException;

class ProductImportReaderTest {

    ProductImportReader reader = new ProductImportReader();

    private static List<Object> templateHeader() {
        List<Object> header = new ArrayList<>();
        for (ProductImportField field : ProductImportField.values()) {
            header.add(field.templateHeader());
        }
        return header;
    }

    private static List<Object> waterRow() {
        return List.of("Nước suối", "500ml", "chai", "Đồ uống", "VAT 8%", "", "", 4000, 6000, 10, "");
    }

    // dòng null = dòng trống thật trong sheet
    private static MockMultipartFile excel(String fileName, Workbook wb, List<List<Object>> rows) throws IOException {
        Sheet sheet = wb.createSheet("SanPham");
        for (int r = 0; r < rows.size(); r++) {
            if (rows.get(r) == null) {
                continue;
            }
            Row row = sheet.createRow(r);
            for (int c = 0; c < rows.get(r).size(); c++) {
                Object value = rows.get(r).get(c);
                if (value instanceof Number number) {
                    row.createCell(c).setCellValue(number.doubleValue());
                } else if (value != null) {
                    row.createCell(c).setCellValue(value.toString());
                }
            }
        }
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        wb.write(out);
        wb.close();
        return new MockMultipartFile("file", fileName, null, out.toByteArray());
    }

    private static MockMultipartFile csv(String fileName, String content) {
        return new MockMultipartFile("file", fileName, "text/csv", content.getBytes(StandardCharsets.UTF_8));
    }

    @Test
    void read_fileMauXlsx_boDongTrong_soDongNhuExcel() throws Exception {
        List<RawProductRow> rows = reader.read(excel("mau.xlsx", new XSSFWorkbook(),
                Arrays.asList(templateHeader(), null, waterRow())));

        assertEquals(1, rows.size());
        RawProductRow row = rows.get(0);
        assertEquals(3, row.rowNumber());
        assertEquals("Nước suối", row.name());
        assertEquals("500ml", row.variantName());
        assertEquals("VAT 8%", row.tax());
        assertEquals("4000", row.costPrice());
        assertEquals("10", row.minimumStock());
        assertEquals("", row.sku());
    }

    @Test
    void read_csvXuongDongTrongNgoacKep_vanLaMotDong() {
        // Alt+Enter trong ô Mô tả, lưu CSV: ô nằm trong ngoặc kép, xuống dòng bên trong là một phần của ô
        String content = "Tên hàng;Mô tả;ĐVT;Thuế GTGT;Giá nhập;Giá bán\r\n"
                + "Nước suối;\"Chai nhựa\nđóng thùng 24\";chai;VAT 8%;4000;6000\r\n"
                + "Kẹo;;gói;VAT 8%;1000;2000\r\n"
                // dấu " giữa ô không có ngoặc (21 inch) là chữ thường, không nuốt các dòng sau
                + "Ống nhựa 21\" xanh;;cây;VAT 8%;1000;2000\r\n"
                + "Bút bi;;cây;VAT 8%;3000;5000\r\n";

        List<RawProductRow> rows = reader.read(csv("xuong-dong.csv", content));

        assertEquals(4, rows.size());
        assertEquals("Chai nhựa\nđóng thùng 24", rows.get(0).description());
        assertEquals("6000", rows.get(0).salePrice());
        assertEquals("Kẹo", rows.get(1).name());
        assertEquals(3, rows.get(1).rowNumber());  // Excel mở file vẫn thấy Kẹo ở dòng 3
        assertEquals("Ống nhựa 21\" xanh", rows.get(2).name());
        assertEquals(5, rows.get(3).rowNumber());
    }

    @Test
    void read_csvChuCoDauBiThayBangDauHoi_baoLuuLaiUtf8() {
        // Excel máy không phải tiếng Việt lưu "CSV" thường: chữ có dấu ngoài bảng mã thành "?", file toàn ASCII nên
        // không bắt được bằng kiểm UTF-8
        String content = "Ten hang;DVT;VAT;Gia von;Gia ban\nN??c su?i;chai;VAT 8%;4000;6000\n";

        AppException e = assertThrows(AppException.class, () -> reader.read(csv("ansi.csv", content)));

        assertEquals("INVALID_ENCODING", e.getCode());
        assertTrue(e.getMessage().contains("Dòng 2"), e.getMessage());
        assertTrue(e.getMessage().contains("CSV UTF-8"), e.getMessage());
    }

    @Test
    void read_csvDauHoiTrongMoTaHopLe_vanNhan() {
        String content = "Tên hàng;ĐVT;Thuế GTGT;Giá nhập;Giá bán;Mô tả\n"
                + "Nước suối;chai;VAT 8%;4000;6000;xem https://shop.vn/sp?id=1\n";

        assertEquals(1, reader.read(csv("url.csv", content)).size());
    }

    @Test
    void read_congThucChuaCoKetQuaLuuSan_tinhLaiKhongDocThanh0() throws Exception {
        // file do script (openpyxl...) tạo: ô công thức không có kết quả lưu sẵn
        XSSFWorkbook wb = new XSSFWorkbook();
        Sheet sheet = wb.createSheet("SanPham");
        List<Object> header = templateHeader();
        Row head = sheet.createRow(0);
        for (int c = 0; c < header.size(); c++) {
            head.createCell(c).setCellValue(header.get(c).toString());
        }
        Row row = sheet.createRow(1);
        row.createCell(0).setCellValue("Nước suối");
        row.createCell(2).setCellValue("chai");
        row.createCell(4).setCellValue("VAT 8%");
        row.createCell(7).setCellValue(4000);
        XSSFCell sale = (XSSFCell) row.createCell(8);
        sale.setCellFormula("H2*1.5");
        if (sale.getCTCell().isSetV()) {
            sale.getCTCell().unsetV();
        }
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        wb.write(out);
        wb.close();

        List<RawProductRow> rows = reader.read(new MockMultipartFile("file", "script.xlsx", null, out.toByteArray()));

        assertEquals("6000", rows.get(0).salePrice());
    }

    @Test
    void read_oSoCoBaChuSoThapPhan_khongBiDocThanhHangNghin() throws Exception {
        // ô số thật 2,125 và 0,125 (bán theo kg) giữ nguyên; chỉ chữ gõ tay "1.500" mới theo quy tắc hàng nghìn
        List<Object> beef = List.of("Thịt bò", "", "kg", "", "VAT 8%", "", "", 2.125, 250000, 0.125, "");
        List<Object> candy = List.of("Kẹo", "", "gói", "", "VAT 8%", "", "", "1.500", 2000, "", "");
        List<RawProductRow> rows = reader.read(excel("so-le.xlsx", new XSSFWorkbook(),
                List.of(templateHeader(), beef, candy)));

        List<ProductDraft> drafts = ProductDraftGrouper.group(rows).drafts();
        ProductDraft.VariantDraft beefVariant = drafts.get(0).variants().get(0);
        assertEquals(0, new BigDecimal("2.125").compareTo(beefVariant.costPrice()), beefVariant.costPrice().toString());
        assertEquals(0, new BigDecimal("250000").compareTo(beefVariant.salePrice()));
        assertEquals(0, new BigDecimal("0.125").compareTo(beefVariant.minimumStock()),
                beefVariant.minimumStock().toString());
        assertEquals(0, new BigDecimal("1500").compareTo(drafts.get(1).variants().get(0).costPrice()));
    }

    @Test
    void read_xlsCu_cungDocDuoc() throws Exception {
        List<RawProductRow> rows = reader.read(excel("cu.xls", new HSSFWorkbook(),
                List.of(templateHeader(), waterRow())));

        assertEquals("Nước suối", rows.get(0).name());
        assertEquals(2, rows.get(0).rowNumber());
    }

    @Test
    void read_csvUtf8Bom_chamPhay_ngoacKep() {
        String content = "﻿Tên hàng;ĐVT;Thuế suất;Giá vốn;Giá bán\n\"Bánh quy; bơ\";hộp;8;20.000;28.000\n";

        List<RawProductRow> rows = reader.read(csv("bang-gia.csv", content));

        assertEquals(1, rows.size());
        assertEquals("Bánh quy; bơ", rows.get(0).name());
        assertEquals("20.000", rows.get(0).costPrice());
        assertEquals(2, rows.get(0).rowNumber());
    }

    @Test
    void read_quaGioiHanDong_baoSoDong() {
        StringBuilder content = new StringBuilder("Tên hàng,ĐVT,Thuế,Giá vốn,Giá bán\n");
        for (int i = 1; i <= ProductImportReader.MAX_ROWS + 1; i++) {
            content.append("Hàng ").append(i).append(",cái,8,1000,2000\n");
        }
        AppException e = assertThrows(AppException.class, () -> reader.read(csv("nhieu.csv", content.toString())));
        assertEquals("TOO_MANY_ROWS", e.getCode());
        assertEquals("File có 501 dòng sản phẩm, mỗi lần nhập tối đa 500 dòng", e.getMessage());
    }

    @Test
    void read_duoiFileKhac_hoacExcelHong_baoDinhDang() {
        AppException pdf = assertThrows(AppException.class,
                () -> reader.read(new MockMultipartFile("file", "bang-gia.pdf", null, new byte[] { 1 })));
        assertEquals("INVALID_FILE_FORMAT", pdf.getCode());
        assertEquals("Vui lòng tải file Excel (.xlsx, .xls) hoặc CSV (.csv, .txt)", pdf.getMessage());

        AppException broken = assertThrows(AppException.class,
                () -> reader.read(new MockMultipartFile("file", "hong.xlsx", null, "không phải excel".getBytes())));
        assertEquals("INVALID_FILE_FORMAT", broken.getCode());
        assertEquals("File Excel không đọc được, vui lòng kiểm tra lại", broken.getMessage());
    }

    @Test
    void read_fileRong_hoacChiCoTieuDe() {
        AppException empty = assertThrows(AppException.class,
                () -> reader.read(new MockMultipartFile("file", "rong.csv", null, new byte[0])));
        assertEquals("Vui lòng chọn file để nhập", empty.getMessage());

        AppException headerOnly = assertThrows(AppException.class,
                () -> reader.read(csv("tieu-de.csv", "Tên hàng,ĐVT,Thuế,Giá vốn,Giá bán\n\n")));
        assertEquals("EMPTY_FILE", headerOnly.getCode());
        assertEquals("File không có dòng sản phẩm nào dưới dòng tiêu đề", headerOnly.getMessage());
    }

    @Test
    void openRoi_rows_theoCotDaChon_tenCotKhacMau() {
        ImportSheet sheet = reader.open(csv("lavie.csv",
                "CỬA HÀNG MINH AN\nTên SP;Đơn vị;VAT(%);Giá mua vào;Giá niêm yết\nNước suối;chai;8;4.000;6.000"));

        assertEquals(3, sheet.lines().size());
        assertEquals(List.of("Tên SP", "Đơn vị", "VAT(%)", "Giá mua vào", "Giá niêm yết"), sheet.cells(1, 2).get(0));
        assertEquals(2, sheet.cells(1, 99).size());

        ColumnMapping mapping = new ColumnMapping(1, Map.of(ProductImportField.NAME, 0, ProductImportField.UNIT, 1,
                ProductImportField.TAX, 2, ProductImportField.COST_PRICE, 3, ProductImportField.SALE_PRICE, 4));
        List<RawProductRow> rows = reader.rows(sheet, mapping);

        assertEquals(1, rows.size());
        assertEquals(3, rows.get(0).rowNumber());
        assertEquals("Nước suối", rows.get(0).name());
        assertEquals("4.000", rows.get(0).costPrice());
        assertEquals("6.000", rows.get(0).salePrice());
    }

    // AI chỉ nhận tối đa 50 ô mỗi dòng; CSV rộng hơn (file xuất từ máy bán hàng) cắt như Excel
    @Test
    void open_csvRongHon50Cot_catCon50Cot() {
        String header = String.join(";", java.util.stream.IntStream.range(0, 60).mapToObj(i -> "Cột " + i).toList());
        ImportSheet sheet = reader.open(csv("rong.csv", header + "\n" + header + "\n"));

        assertEquals(ProductImportReader.MAX_COLUMNS, sheet.lines().get(0).cells().size());
        assertEquals(ProductImportReader.MAX_COLUMNS, sheet.lines().get(1).cells().size());
    }
}
