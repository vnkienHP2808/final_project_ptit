package com.smallbizmanager.backend.service.productimport;

import static com.smallbizmanager.backend.service.productimport.ProductImportField.COST_PRICE;
import static com.smallbizmanager.backend.service.productimport.ProductImportField.NAME;
import static com.smallbizmanager.backend.service.productimport.ProductImportField.SALE_PRICE;
import static com.smallbizmanager.backend.service.productimport.ProductImportField.TAX;
import static com.smallbizmanager.backend.service.productimport.ProductImportField.UNIT;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;

import org.junit.jupiter.api.Test;

import com.smallbizmanager.backend.dto.response.ProductImportColumnsView;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.service.productimport.ProductImportColumns.Resolved;
import com.smallbizmanager.backend.service.productimport.ProductImportColumns.Source;

import tools.jackson.databind.json.JsonMapper;

// Chọn cột cho một lần xem trước (spec 2026-11-27-product-import §5.1, §6): người dùng chọn > theo tên > AI
class ProductImportColumnsTest {

    final AiColumnMapper ai = mock(AiColumnMapper.class);
    final ProductImportColumns columns = new ProductImportColumns(ai, JsonMapper.builder().build());

    @SafeVarargs
    static ImportSheet sheet(List<String>... rows) {
        List<ImportSheet.Line> lines = new ArrayList<>();
        for (int i = 0; i < rows.length; i++) {
            lines.add(new ImportSheet.Line(i + 1, rows[i], Set.of()));
        }
        return new ImportSheet(lines, true);
    }

    static final ImportSheet ODD = sheet(
            List.of("CỬA HÀNG MINH AN"),
            List.of("Tên hàng", "ĐVT", "Thuế", "Giá mua vào", "Giá niêm yết"),
            List.of("Nước suối", "chai", "8", "4.000", "6.000", "", ""));

    // dòng tên bảng "SẢN PHẨM" khớp một trường; dòng tiêu đề thật không khớp tên nào
    static final ImportSheet TITLED = sheet(
            List.of("SẢN PHẨM"),
            List.of("Ngày 28/11/2026"),
            List.of("Tên", "Đơn vị đo", "Thuế suất áp dụng", "Giá vào", "Giá ra"),
            List.of("Nước suối", "chai", "8", "4.000", "6.000"));

    @Test
    void resolve_dongTenBangKhopMotTruong_khongEpAiDungDongDo() {
        when(ai.enabled()).thenReturn(true);
        Map<ProductImportField, Integer> all = Map.of(NAME, 0, UNIT, 1, TAX, 2, COST_PRICE, 3, SALE_PRICE, 4);
        when(ai.map(TITLED, -1, null)).thenReturn(Optional.of(new ColumnMapping(2, all)));

        ProductImportColumns.Resolved resolved = columns.resolve(TITLED, null, null);

        assertEquals(2, resolved.mapping().headerIndex());
        assertEquals(all, resolved.mapping().columns());
        verify(ai).map(TITLED, -1, null);
    }

    @Test
    void resolve_dongKhopYeuMaAiChonDungDongDo_giuCotDaKhopTen() {
        // chỉ "Mặt hàng" khớp tên (NAME); "VAT%" sẽ khớp TAX nên không dùng ở đây
        ImportSheet weak = sheet(
                List.of("Mặt hàng", "Cách tính", "Loại thuế", "Giá vào", "Giá ra"),
                List.of("Nước suối", "chai", "8", "4.000", "6.000"));
        when(ai.enabled()).thenReturn(true);
        // AI ghép NAME sang cột 4 (sai); cột khớp tên (NAME = 0) phải thắng như các trường hợp khác
        when(ai.map(weak, -1, null)).thenReturn(Optional.of(new ColumnMapping(0,
                Map.of(NAME, 4, UNIT, 1, TAX, 2, COST_PRICE, 3))));

        ProductImportColumns.Resolved resolved = columns.resolve(weak, null, null);

        assertEquals(0, resolved.mapping().headerIndex());
        assertEquals(0, resolved.mapping().columns().get(NAME));
    }

    @Test
    void resolve_duCotTheoTen_khongGoiAi_khongCoBangGhepCot() {
        ImportSheet sheet = sheet(List.of("Tên hàng", "ĐVT", "Thuế", "Giá vốn", "Giá bán"));

        Resolved resolved = columns.resolve(sheet, null, null);

        assertEquals(Source.HEADER, resolved.source());
        assertNull(ProductImportColumns.view(sheet, resolved));
        verify(ai, never()).map(any(), anyInt(), any());
    }

    @Test
    void resolve_coTat_cauBaoNhuDot1() {
        when(ai.enabled()).thenReturn(false);

        AppException e = assertThrows(AppException.class, () -> columns.resolve(ODD, null, null));

        assertEquals("Không tìm thấy cột: Giá nhập, Giá bán. Tải file mẫu để xem tên cột", e.getMessage());
        verify(ai, never()).map(any(), anyInt(), any());
    }

    @Test
    void resolve_aiKhongTraLoi_baoThieuCotVaChuaGhepDuoc() {
        when(ai.enabled()).thenReturn(true);
        when(ai.map(ODD, 1, null)).thenReturn(Optional.empty());

        AppException e = assertThrows(AppException.class, () -> columns.resolve(ODD, null, null));

        assertEquals("MISSING_COLUMNS", e.getCode());
        assertEquals("Không tìm thấy cột: Giá nhập, Giá bán. Chưa ghép cột tự động được, vui lòng đặt tên cột theo "
                + "file mẫu", e.getMessage());
    }

    @Test
    void resolve_aiGhepPhanThieu_cotTheoTenGiuNguyen() {
        when(ai.enabled()).thenReturn(true);
        when(ai.map(ODD, 1, null)).thenReturn(Optional.of(new ColumnMapping(1,
                Map.of(NAME, 4, COST_PRICE, 3, SALE_PRICE, 4))));

        Resolved resolved = columns.resolve(ODD, null, null);

        assertEquals(Source.AI, resolved.source());
        assertEquals(Map.of(NAME, 0, UNIT, 1, TAX, 2, COST_PRICE, 3, SALE_PRICE, 4), resolved.mapping().columns());
        ProductImportColumnsView view = ProductImportColumns.view(ODD, resolved);
        assertEquals("AI", view.source());
        assertEquals(1, view.headerIndex());
        assertEquals(2, view.headerRowNumber());
        assertEquals(List.of("Tên hàng", "ĐVT", "Thuế", "Giá mua vào", "Giá niêm yết"), view.headers());
        assertEquals(4, view.columns().get("SALE_PRICE"));
        assertEquals(List.of(), view.missing());
        assertEquals(11, view.fields().size());
        assertEquals(new ProductImportColumnsView.FieldView("NAME", "Tên sản phẩm", true), view.fields().get(0));
    }

    @Test
    void resolve_aiVanThieu_bangGhepCotBaoTruongThieu() {
        when(ai.enabled()).thenReturn(true);
        when(ai.map(ODD, 1, null)).thenReturn(Optional.of(new ColumnMapping(1, Map.of(SALE_PRICE, 4))));

        Resolved resolved = columns.resolve(ODD, null, null);

        assertEquals(List.of("Giá nhập"), resolved.mapping().missing());
        assertEquals(List.of("Giá nhập"), ProductImportColumns.view(ODD, resolved).missing());
    }

    @Test
    void resolve_nguoiDungDaChon_khongGoiAi() {
        Resolved resolved = columns.resolve(ODD, "{\"headerIndex\":1,\"columns\":{\"NAME\":0,\"UNIT\":1}}", null);

        assertEquals(Source.USER, resolved.source());
        assertEquals(Map.of(NAME, 0, UNIT, 1), resolved.mapping().columns());
        assertEquals(List.of("Thuế GTGT", "Giá nhập", "Giá bán"), resolved.mapping().missing());
        verify(ai, never()).map(any(), anyInt(), any());
        verify(ai, never()).enabled();
    }

    @Test
    void resolve_cotChonKhongPhaiJson_baoChonLai() {
        AppException e = assertThrows(AppException.class, () -> columns.resolve(ODD, "{not json", null));

        assertEquals("INVALID_COLUMNS", e.getCode());
        assertEquals("Cột đã chọn không đọc được, vui lòng chọn lại", e.getMessage());
    }

    @Test
    void resolve_cotChonLaNull_baoChonLaiKhongLoi500() {
        AppException e = assertThrows(AppException.class, () -> columns.resolve(ODD, "null", null));

        assertEquals("INVALID_COLUMNS", e.getCode());
        assertEquals("Cột đã chọn không đọc được, vui lòng chọn lại", e.getMessage());
    }
}
