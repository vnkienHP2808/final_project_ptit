package com.smallbizmanager.backend.service.productimport;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.math.BigDecimal;
import java.util.Arrays;
import java.util.List;

import org.junit.jupiter.api.Test;

import com.smallbizmanager.backend.dto.request.ProductDraft;
import com.smallbizmanager.backend.dto.response.ProductImportErrorRow;

// Gộp dòng cùng tên thành biến thể của một sản phẩm (spec 2026-11-27-product-import §5.3)
class ProductDraftGrouperTest {

    private static RawProductRow row(int n, String name, String variant, String unit, String tax, String sku,
            String cost, String sale) {
        return new RawProductRow(n, name, variant, unit, "Đồ uống", tax, sku, "", cost, sale, "", "");
    }

    private static RawProductRow stock(int n, String name, String cost, String minimum) {
        return new RawProductRow(n, name, "", "kg", "Đồ khô", "8", "", "", cost, "", minimum, "");
    }

    @Test
    void group_fileCsvChamThapPhan_tonToiThieuHaiPhayMotHaiLam() {
        ProductDraftGrouper.Result result = ProductDraftGrouper.group(List.of(
                stock(2, "Đường", "18.5", "2.125"),
                stock(3, "Muối", "7000", "1.250")));

        assertTrue(result.errors().isEmpty());
        assertEquals(0, new BigDecimal("2.125").compareTo(result.drafts().get(0).variants().get(0).minimumStock()));
        assertEquals(0, new BigDecimal("1.25").compareTo(result.drafts().get(1).variants().get(0).minimumStock()));
    }

    @Test
    void group_fileCsvKieuVietNam_motNhomBaSoVanLaHangNghin() {
        ProductDraftGrouper.Result result = ProductDraftGrouper.group(List.of(
                stock(2, "Đường", "18,5", "2.125"),
                stock(3, "Muối", "7000", "")));

        assertEquals(0, new BigDecimal("2125").compareTo(result.drafts().get(0).variants().get(0).minimumStock()));
    }

    @Test
    void group_cungTenLaBienThe_bienTheTrongLaTieuChuan() {
        ProductDraftGrouper.Result result = ProductDraftGrouper.group(List.of(
                row(2, "Nước suối", "500ml", "chai", "VAT 8%", "NS-500", "4.000", "6.000"),
                row(3, "nước  suối", "", "chai", "VAT 8%", "", "8000", "11000"),
                row(4, "Bánh quy", "", "hộp", "8", "", "20000", "28000")));

        assertTrue(result.errors().isEmpty());
        assertEquals(2, result.drafts().size());
        ProductDraft water = result.drafts().get(0);
        assertEquals("Nước suối", water.name());
        assertEquals("chai", water.unit());
        assertEquals(List.of("500ml", "Tiêu chuẩn"),
                water.variants().stream().map(ProductDraft.VariantDraft::variantName).toList());
        assertEquals("NS-500", water.variants().get(0).sku());
        assertNull(water.variants().get(1).sku());
        assertEquals(new BigDecimal("4000"), water.variants().get(0).costPrice());
        assertEquals(3, water.variants().get(1).rowNumber());
    }

    @Test
    void group_cungTenKhacDonVi_boCaSanPham_baoDuSoDong() {
        ProductDraftGrouper.Result result = ProductDraftGrouper.group(List.of(
                row(2, "Bia lon", "", "lon", "VAT 10%", "", "9000", "12000"),
                row(3, "Bia lon", "Thùng 24", "thùng", "VAT 10%", "", "210000", "280000")));

        assertTrue(result.drafts().isEmpty());
        ProductImportErrorRow error = result.errors().get(0);
        assertEquals(List.of(2, 3), error.rowNumbers());
        assertEquals("Bia lon", error.productName());
        assertEquals("Cùng tên sản phẩm nhưng khác đơn vị tính: lon / thùng", error.message());
    }

    @Test
    void group_thieuTen_hoacGiaKhongPhaiSo_baoTheoDong() {
        ProductDraftGrouper.Result result = ProductDraftGrouper.group(List.of(
                row(5, "Kẹo dẻo", "", "gói", "8", "", "liên hệ", "5000"),
                row(6, "", "", "gói", "8", "", "1000", "2000")));

        assertTrue(result.drafts().isEmpty());
        assertTrue(result.errors().contains(new ProductImportErrorRow(List.of(6), null, "Thiếu tên sản phẩm")));
        assertTrue(result.errors().contains(
                new ProductImportErrorRow(List.of(5), "Kẹo dẻo", "Dòng 5: Giá nhập không phải số")));
    }

    @Test
    void mergeSameName_gopBanNhapCungTenGiongThongTinChung_tenTrongKhongGop() {
        ProductDraft a = new ProductDraft("Nước suối", null, null, "chai", "8%",
                List.of(new ProductDraft.VariantDraft(2, null, null, "500ml", BigDecimal.ONE, BigDecimal.TEN, null)));
        ProductDraft b = new ProductDraft(" nước SUỐI ", "Lavie", null, "Chai", "8%",
                Arrays.asList(new ProductDraft.VariantDraft(5, null, null, "1L", BigDecimal.ONE, BigDecimal.TEN, null),
                        null));
        ProductDraft other = new ProductDraft("Bánh quy", null, null, "hộp", "8%", List.of());
        ProductDraft blank1 = new ProductDraft(" ", null, null, "chai", "8%", List.of());
        ProductDraft blank2 = new ProductDraft(null, null, null, "chai", "8%", List.of());

        List<ProductDraft> merged = ProductDraftGrouper.mergeSameName(List.of(a, other, b, blank1, blank2));

        assertEquals(4, merged.size());
        assertEquals("Nước suối", merged.get(0).name());
        assertEquals("Lavie", merged.get(0).description());
        assertEquals(List.of(2, 5), merged.get(0).variants().stream().map(ProductDraft.VariantDraft::rowNumber).toList());
        assertEquals("Bánh quy", merged.get(1).name());
        assertSame(blank1, merged.get(2));
        assertSame(blank2, merged.get(3));
    }

    @Test
    void mergeSameName_khacDonViTinh_deRieng() {
        ProductDraft a = new ProductDraft("Sữa", null, null, "hộp", "8%", List.of());
        ProductDraft b = new ProductDraft("Sữa", null, null, "thùng", "8%", List.of());

        assertEquals(List.of(a, b), ProductDraftGrouper.mergeSameName(List.of(a, b)));
    }

    @Test
    void mergeSameName_baBanCungTenHaiGiongMotKhac_gopHaiBanGiong() {
        ProductDraft a = new ProductDraft("Sữa", null, null, "hộp", "8%",
                List.of(new ProductDraft.VariantDraft(2, null, null, "Có đường", BigDecimal.ONE, BigDecimal.TEN, null)));
        ProductDraft c = new ProductDraft("Sữa", null, null, "thùng", "8%",
                List.of(new ProductDraft.VariantDraft(3, null, null, "48 hộp", BigDecimal.ONE, BigDecimal.TEN, null)));
        ProductDraft b = new ProductDraft("sữa", null, null, "Hộp", "8%",
                List.of(new ProductDraft.VariantDraft(4, null, null, "Không đường", BigDecimal.ONE, BigDecimal.TEN,
                        null)));

        List<ProductDraft> merged = ProductDraftGrouper.mergeSameName(List.of(a, c, b));

        assertEquals(2, merged.size());
        assertEquals(List.of(2, 4), merged.get(0).variants().stream().map(ProductDraft.VariantDraft::rowNumber).toList());
        assertEquals("hộp", merged.get(0).unit());
        assertSame(c, merged.get(1));
    }
}
