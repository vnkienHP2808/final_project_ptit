package com.smallbizmanager.backend.service.productimport;

import static com.smallbizmanager.backend.service.productimport.ProductImportField.CATEGORY;
import static com.smallbizmanager.backend.service.productimport.ProductImportField.COST_PRICE;
import static com.smallbizmanager.backend.service.productimport.ProductImportField.NAME;
import static com.smallbizmanager.backend.service.productimport.ProductImportField.SALE_PRICE;
import static com.smallbizmanager.backend.service.productimport.ProductImportField.SKU;
import static com.smallbizmanager.backend.service.productimport.ProductImportField.TAX;
import static com.smallbizmanager.backend.service.productimport.ProductImportField.UNIT;
import static com.smallbizmanager.backend.service.productimport.ProductImportField.VARIANT_NAME;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.junit.jupiter.api.Test;

import com.smallbizmanager.backend.dto.request.ProductImportColumnChoice;
import com.smallbizmanager.backend.exception.AppException;

// Nhận cột theo tên, không theo thứ tự; dòng tiêu đề có thể không ở dòng đầu (spec 2026-11-27-product-import §5.1)
class ColumnMappingTest {

    @Test
    void detect_tieuDeKhongODongDau_tenCotKhac_daoThuTu() {
        List<List<String>> rows = List.of(
                List.of("CỬA HÀNG TẠP HÓA MINH AN"),
                List.of("Bảng giá ngày 01/11/2026"),
                List.of("Mã hàng", "Tên hàng", "ĐVT", "Giá bán lẻ", "Giá vốn", "Thuế suất (%)"),
                List.of("SP01", "Nước suối", "chai", "6.000", "4.000", "8"));

        ColumnMapping mapping = ColumnMapping.detect(rows);

        assertEquals(2, mapping.headerIndex());
        List<String> data = rows.get(3);
        assertEquals("SP01", mapping.get(data, SKU));
        assertEquals("Nước suối", mapping.get(data, NAME));
        assertEquals("chai", mapping.get(data, UNIT));
        assertEquals("6.000", mapping.get(data, SALE_PRICE));
        assertEquals("4.000", mapping.get(data, COST_PRICE));
        assertEquals("8", mapping.get(data, TAX));
        assertEquals("", mapping.get(data, CATEGORY));
    }

    @Test
    void detect_tieuDeFileMau_nhanDuMoiCot() {
        List<String> header = Arrays.stream(ProductImportField.values()).map(ProductImportField::templateHeader).toList();

        ColumnMapping mapping = ColumnMapping.detect(List.of(header));

        assertEquals(0, mapping.headerIndex());
        for (ProductImportField field : ProductImportField.values()) {
            assertEquals(field.ordinal(), mapping.columns().get(field), field.name());
        }
    }

    @Test
    void detect_thieuCotBatBuoc_baoDuTenCotThieu() {
        AppException e = assertThrows(AppException.class,
                () -> ColumnMapping.detect(List.of(List.of("Tên hàng", "Đơn giá"))));
        assertEquals("MISSING_COLUMNS", e.getCode());
        assertEquals("Không tìm thấy cột: Đơn vị tính, Thuế GTGT, Giá nhập, Giá bán. Tải file mẫu để xem tên cột",
                e.getMessage());
    }

    @Test
    void key_boDauHoaThuongSaoVaNgoac_nameKeyGiuDau() {
        assertEquals("don vi tinh", ProductImportText.key("Đơn vị tính *"));
        assertEquals("sku", ProductImportText.key("SKU (để trống = tự sinh)"));
        assertEquals("nước suối", ProductImportText.nameKey("  Nước   SUỐI "));
        assertEquals("", ProductImportText.nameKey(null));
    }

    @SafeVarargs
    private static ImportSheet sheet(List<String>... rows) {
        List<ImportSheet.Line> lines = new ArrayList<>();
        for (int i = 0; i < rows.length; i++) {
            lines.add(new ImportSheet.Line(i + 1, rows[i], Set.of()));
        }
        return new ImportSheet(lines, true);
    }

    @Test
    void byName_khongKhopCotNao_khongBaoLoi_thieuDuNamTruong() {
        ColumnMapping mapping = ColumnMapping.byName(List.of(
                List.of("Product", "Unit", "Cost", "Price"), List.of("Water", "bottle", "4000", "6000")));

        assertEquals(-1, mapping.headerIndex());
        assertEquals(Map.of(), mapping.columns());
        assertEquals(List.of("Tên sản phẩm", "Đơn vị tính", "Thuế GTGT", "Giá nhập", "Giá bán"), mapping.missing());
    }

    @Test
    void requireComplete_thieuCot_cauBaoNhuDot1() {
        ColumnMapping mapping = ColumnMapping.byName(List.of(List.of("Tên hàng", "ĐVT", "Thuế")));

        AppException e = assertThrows(AppException.class, mapping::requireComplete);
        assertEquals("MISSING_COLUMNS", e.getCode());
        assertEquals("Không tìm thấy cột: Giá nhập, Giá bán. Tải file mẫu để xem tên cột", e.getMessage());
    }

    @Test
    void fillFrom_cotNhanTheoTenThang_cotDaDungKhongLayLai() {
        ColumnMapping byName = new ColumnMapping(2, Map.of(NAME, 1));
        ColumnMapping ai = new ColumnMapping(0, Map.of(NAME, 0, UNIT, 1, COST_PRICE, 3));

        ColumnMapping merged = byName.fillFrom(ai);

        assertEquals(2, merged.headerIndex());
        assertEquals(Map.of(NAME, 1, COST_PRICE, 3), merged.columns());
    }

    @Test
    void fillFrom_khongCoDongTieuDeTheoTen_layDongCuaAi() {
        ColumnMapping merged = new ColumnMapping(-1, Map.of()).fillFrom(new ColumnMapping(3, Map.of(NAME, 0)));

        assertEquals(3, merged.headerIndex());
        assertEquals(Map.of(NAME, 0), merged.columns());
    }

    @Test
    void fromChoice_cotNguoiDungChon_cotTrongLaKhongDung() {
        Map<String, Integer> columns = new LinkedHashMap<>();
        columns.put("NAME", 0);
        columns.put("VARIANT_NAME", null);
        columns.put("COST_PRICE", 3);

        ColumnMapping mapping = ColumnMapping.fromChoice(new ProductImportColumnChoice(1, columns),
                sheet(List.of("CỬA HÀNG"), List.of("Tên SP", "Đơn vị", "VAT", "Giá mua vào")));

        assertEquals(1, mapping.headerIndex());
        assertEquals(Map.of(NAME, 0, COST_PRICE, 3), mapping.columns());
        assertNull(mapping.columns().get(VARIANT_NAME));
    }

    @Test
    void fromChoice_haiTruongCungMotCot_baoTenCot() {
        Map<String, Integer> columns = new LinkedHashMap<>();
        columns.put("SALE_PRICE", 3);
        columns.put("COST_PRICE", 3);

        AppException e = assertThrows(AppException.class, () -> ColumnMapping.fromChoice(
                new ProductImportColumnChoice(0, columns), sheet(List.of("a", "b", "c", "d"))));
        assertEquals("INVALID_COLUMNS", e.getCode());
        assertEquals("Cột D được chọn cho cả Giá nhập và Giá bán", e.getMessage());
    }

    @Test
    void fromChoice_truongLaHoacDongTieuDeSai_baoLoi() {
        ImportSheet one = sheet(List.of("a", "b"));
        AppException unknown = assertThrows(AppException.class, () -> ColumnMapping.fromChoice(
                new ProductImportColumnChoice(0, Map.of("PRICE", 1)), one));
        assertEquals("Trường không hợp lệ: PRICE", unknown.getMessage());
        AppException header = assertThrows(AppException.class, () -> ColumnMapping.fromChoice(
                new ProductImportColumnChoice(1, Map.of("NAME", 0)), one));
        assertEquals("Dòng tiêu đề đã chọn không hợp lệ, vui lòng chọn lại file", header.getMessage());
        AppException far = assertThrows(AppException.class, () -> ColumnMapping.fromChoice(
                new ProductImportColumnChoice(0, Map.of("NAME", 50)), one));
        assertEquals("Cột đã chọn cho Tên sản phẩm không có trong file", far.getMessage());
    }

    // AI được gửi 15 dòng đầu khi chưa biết dòng tiêu đề, nên tiêu đề người dùng gửi lại có thể ở dòng 11-15
    @Test
    void fromChoice_dongTieuDeTrong15DongDau_vanNhan() {
        List<List<String>> rows = new ArrayList<>();
        for (int i = 0; i < 11; i++) {
            rows.add(List.of("dòng tên cửa hàng " + i));
        }
        rows.add(List.of("Product", "Unit"));
        rows.add(List.of("Nước suối", "chai"));
        ImportSheet sheet = sheet(rows.toArray(List[]::new));

        assertEquals(11, ColumnMapping.fromChoice(new ProductImportColumnChoice(11, Map.of("NAME", 0)), sheet)
                .headerIndex());
        AppException tooFar = assertThrows(AppException.class, () -> ColumnMapping.fromChoice(
                new ProductImportColumnChoice(ColumnMapping.HEADER_SCAN_ROWS + AiColumnMapper.SAMPLE_ROWS,
                        Map.of("NAME", 0)), sheet(rows.toArray(List[]::new))));
        assertEquals("INVALID_COLUMNS", tooFar.getCode());
    }

    @Test
    void letter_nhuExcel() {
        assertEquals("A", ColumnMapping.letter(0));
        assertEquals("Z", ColumnMapping.letter(25));
        assertEquals("AA", ColumnMapping.letter(26));
        assertEquals("AX", ColumnMapping.letter(49));
    }

    @Test
    void confident_canKhopTuHaiTruong_tableHeaderCanBaTruongHoacCotGia() {
        ColumnMapping title = ColumnMapping.byName(List.of(List.of("SẢN PHẨM")));
        ColumnMapping notes = ColumnMapping.byName(List.of(List.of("Sản phẩm", "Ghi chú")));
        ColumnMapping priced = ColumnMapping.byName(List.of(List.of("Tên hàng", "Giá bán")));
        ColumnMapping odd = ColumnMapping.byName(List.of(List.of("Tên hàng", "ĐVT", "Thuế", "Giá mua vào")));

        assertFalse(title.confident());
        assertTrue(notes.confident());
        assertFalse(title.tableHeader());
        assertFalse(notes.tableHeader());
        assertTrue(priced.tableHeader());
        assertTrue(odd.tableHeader());
        assertEquals(-1, ColumnMapping.NONE.headerIndex());
        assertTrue(ColumnMapping.NONE.columns().isEmpty());
    }
}
