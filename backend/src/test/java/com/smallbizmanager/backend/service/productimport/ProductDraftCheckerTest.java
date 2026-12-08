package com.smallbizmanager.backend.service.productimport;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.lenient;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.Arrays;
import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.smallbizmanager.backend.dto.response.ProductImportErrorRow;
import com.smallbizmanager.backend.dto.request.ProductDraft;
import com.smallbizmanager.backend.dto.request.ProductDraft.VariantDraft;
import com.smallbizmanager.backend.entity.Category;
import com.smallbizmanager.backend.entity.ProductVariant;
import com.smallbizmanager.backend.entity.TaxCategory;
import com.smallbizmanager.backend.repository.CategoryRepository;
import com.smallbizmanager.backend.repository.ProductRepository;
import com.smallbizmanager.backend.repository.ProductVariantRepository;
import com.smallbizmanager.backend.repository.TaxCategoryRepository;
import com.smallbizmanager.backend.service.TaxCategoryValidator;

// Kiểm tra chạy cả lúc xem trước và lúc xác nhận (spec 2026-11-27-product-import §5.4)
@ExtendWith(MockitoExtension.class)
class ProductDraftCheckerTest {

    static final LocalDate TODAY = LocalDate.of(2026, 11, 27);

    @Mock TaxCategoryRepository taxCategoryRepository;
    @Mock CategoryRepository categoryRepository;
    @Mock ProductRepository productRepository;
    @Mock ProductVariantRepository productVariantRepository;

    ProductDraftChecker checker;

    private static TaxCategory tax(long id, String name, String rate, LocalDate from, LocalDate to) {
        TaxCategory tax = new TaxCategory();
        tax.setId(id);
        tax.setName(name);
        tax.setRate(new BigDecimal(rate));
        tax.setEffectiveFrom(from);
        tax.setEffectiveTo(to);
        return tax;
    }

    private static Category category(long id, String name, boolean deleted) {
        Category category = new Category();
        category.setId(id);
        category.setName(name);
        category.setIsDeleted(deleted);
        return category;
    }

    private static ProductVariant variant(String sku, String barcode) {
        ProductVariant variant = new ProductVariant();
        variant.setSku(sku);
        variant.setBarcode(barcode);
        return variant;
    }

    private static VariantDraft v(int row, String sku, String barcode, String name, String cost, String sale) {
        return new VariantDraft(row, sku, barcode, name,
                cost == null ? null : new BigDecimal(cost), sale == null ? null : new BigDecimal(sale), null);
    }

    private static ProductDraft draft(String name, String category, String tax, VariantDraft... variants) {
        return new ProductDraft(name, null, category, "chai", tax, List.of(variants));
    }

    @BeforeEach
    void setUp() {
        checker = new ProductDraftChecker(taxCategoryRepository, new TaxCategoryValidator(taxCategoryRepository),
                categoryRepository, productRepository, productVariantRepository);
        LocalDate from = LocalDate.of(2025, 7, 1);
        lenient().when(taxCategoryRepository.findAll()).thenReturn(List.of(
                tax(1, "VAT 0%", "0", from, null),
                tax(2, "VAT 5%", "5", from, null),
                tax(3, "VAT 8%", "8", from, LocalDate.of(2026, 12, 31)),
                tax(4, "VAT 10%", "10", from, null),
                tax(5, "Không chịu thuế", "0", from, null),
                tax(6, "VAT 8% cũ", "8", LocalDate.of(2024, 1, 1), LocalDate.of(2025, 6, 30))));
        lenient().when(categoryRepository.findAll()).thenReturn(List.of(
                category(7, "Đồ uống", false), category(8, "Hàng ngừng bán", true)));
        lenient().when(productRepository.findActiveNames()).thenReturn(List.of("Bánh quy bơ"));
        lenient().when(productVariantRepository.findBySkuIn(any())).thenReturn(List.of(variant("SKU-CO-SAN", "111")));
        lenient().when(productVariantRepository.findByBarcodeIn(any()))
                .thenReturn(List.of(variant("x", "8930000000001")));
    }

    private String onlyError(ProductDraftChecker.Result result) {
        assertTrue(result.valid().isEmpty(), "không được có sản phẩm hợp lệ");
        assertEquals(1, result.errors().size());
        return result.errors().get(0).message();
    }

    @Test
    void check_hopLe_traTenChuanVaId() {
        ProductDraftChecker.Result result = checker.check(List.of(
                draft(" nước suối lavie ", "đồ uống", "8", v(2, "LV-500", null, "500ml", "4000", "6000"))), TODAY);

        assertTrue(result.errors().isEmpty());
        ProductDraftChecker.CheckedProduct checked = result.valid().get(0);
        assertEquals(3L, checked.taxCategoryId());
        assertEquals(7L, checked.categoryId());
        assertEquals("nước suối lavie", checked.draft().name());
        assertEquals("VAT 8%", checked.draft().taxName());
        assertEquals("Đồ uống", checked.draft().categoryName());
        assertEquals(BigDecimal.ZERO, checked.draft().variants().get(0).minimumStock());
    }

    @Test
    void check_thue0PhanTramCoHaiMuc_batGhiDungTen() {
        assertEquals("Có nhiều mức thuế 0%: VAT 0%, Không chịu thuế. Ghi đúng tên mức thuế",
                onlyError(checker.check(List.of(draft("Gạo", null, "0", v(2, null, null, "5kg", "1", "2"))), TODAY)));
    }

    @Test
    void check_thueKhongCo_lietKeMucConHieuLuc() {
        assertEquals("Không có mức thuế 'KCT' còn hiệu lực. Dùng một trong: VAT 0%, Không chịu thuế, VAT 5%, VAT 8%, "
                + "VAT 10%",
                onlyError(checker.check(List.of(draft("Gạo", null, "KCT", v(2, null, null, "5kg", "1", "2"))), TODAY)));
    }

    @Test
    void check_thueHetHieuLucLucXacNhan() {
        // xem trước ngày 31/12/2026 còn VAT 8%, xác nhận ngày 02/01/2027 thì mức này đã hết hiệu lực
        String message = onlyError(checker.check(
                List.of(draft("Nước ngọt", null, "VAT 8%", v(2, null, null, "Lon", "7000", "10000"))),
                LocalDate.of(2027, 1, 2)));
        assertTrue(message.startsWith("Không có mức thuế 'VAT 8%' còn hiệu lực"), message);
    }

    @Test
    void check_nhomHangKhongCoHoacDaXoa() {
        assertEquals("Không có nhóm hàng 'Hàng ngừng bán'. Tạo nhóm trước hoặc để trống",
                onlyError(checker.check(List.of(draft("Kẹo", "Hàng ngừng bán", "8",
                        v(2, null, null, "Gói", "1", "2"))), TODAY)));
    }

    @Test
    void check_trungTenSanPhamDangBan() {
        assertEquals("Đã có sản phẩm cùng tên. Thêm biến thể cho sản phẩm đó trong trang Sản phẩm",
                onlyError(checker.check(List.of(draft("BÁNH QUY BƠ", null, "8",
                        v(2, null, null, "Hộp", "1", "2"))), TODAY)));
    }

    @Test
    void check_skuMaVachLapTrongFileHoacDaCo() {
        ProductDraftChecker.Result result = checker.check(List.of(
                draft("Sữa A", null, "8", v(2, "A1", null, "Hộp", "1", "2")),
                draft("Sữa B", null, "8", v(3, "A1", null, "Hộp", "1", "2")),
                draft("Sữa C", null, "8", v(4, "SKU-CO-SAN", null, "Hộp", "1", "2")),
                draft("Sữa D", null, "8", v(5, null, "8930000000001", "Hộp", "1", "2"))), TODAY);

        assertTrue(result.valid().isEmpty());
        assertEquals(List.of("Dòng 2: SKU 'A1' lặp lại trong file", "Dòng 3: SKU 'A1' lặp lại trong file",
                "Dòng 4: SKU đã tồn tại: SKU-CO-SAN", "Dòng 5: mã vạch đã tồn tại: 8930000000001"),
                result.errors().stream().map(e -> e.message()).toList());
    }

    @Test
    void check_thieuGia_giaAm_trungTenBienThe() {
        ProductDraftChecker.Result result = checker.check(List.of(
                draft("Trà", null, "8", v(4, null, null, "Gói", "1", null)),
                draft("Cà phê", null, "8", v(5, null, null, "Gói", "-1", "2")),
                draft("Ca cao", null, "8", v(6, null, null, "Tiêu chuẩn", "1", "2"), v(7, null, null, null, "1", "2"))),
                TODAY);

        assertEquals(List.of("Dòng 4: thiếu giá bán", "Dòng 5: giá nhập không được âm",
                "Dòng 7: trùng tên biến thể 'Tiêu chuẩn'"),
                result.errors().stream().map(e -> e.message()).toList());
        assertEquals(List.of(6, 7), result.errors().get(2).rowNumbers());
    }

    @Test
    void check_boQuaPhanTuNull() {
        ProductDraftChecker.Result result = checker.check(Arrays.asList(
                null, draft("Nước", null, "8", v(2, null, null, "Chai", "1", "2"))), TODAY);
        assertEquals(1, result.valid().size());
    }

    @Test
    void check_haiBanNhapCungTen_gopThanhMotSanPhamNhieuBienThe() {
        // bảng sửa (Đợt 3): đổi tên sản phẩm B cho trùng A để gộp thành biến thể
        ProductDraft first = draft("Nước suối", null, "VAT 8%", v(2, null, null, "500ml", "4000", "6000"));
        ProductDraft again = draft("Nước suối", null, "VAT 8%", v(5, null, null, "1L", "8000", "11000"));

        ProductDraftChecker.Result result = checker.check(List.of(first, again), TODAY);

        assertTrue(result.errors().isEmpty(), () -> result.errors().toString());
        assertEquals(1, result.valid().size());
        assertEquals(List.of("500ml", "1L"), result.valid().get(0).draft().variants().stream()
                .map(VariantDraft::variantName).toList());
    }

    @Test
    void check_haiBanNhapCungTenGhiThueKhacChuCungMuc_vanGop() {
        // bản hợp lệ đã đổi thuế sang tên chuẩn ("VAT 10%"), bản lỗi còn chữ người dùng ghi ("10%"): cùng một mức thuế
        ProductDraft first = draft("Nước suối", null, "VAT 10%", v(2, null, null, "500ml", "4000", "6000"));
        ProductDraft again = draft("nước suối", null, "10%", v(5, null, null, "1L", "8000", "11000"));

        ProductDraftChecker.Result result = checker.check(List.of(first, again), TODAY);

        assertTrue(result.errors().isEmpty(), () -> result.errors().toString());
        assertEquals(1, result.valid().size());
        assertEquals("VAT 10%", result.valid().get(0).draft().taxName());
        assertEquals(List.of("500ml", "1L"), result.valid().get(0).draft().variants().stream()
                .map(VariantDraft::variantName).toList());
    }

    @Test
    void check_baBanNhapCungTenHaiGiongMotKhac_gopHaiBanGiongBaoBanKhac() {
        ProductDraft a = draft("Nước suối", null, "VAT 10%", v(2, null, null, "500ml", "4000", "6000"));
        ProductDraft c = draft("Nước suối", null, "VAT 8%", v(3, null, null, "Thùng", "90000", "120000"));
        ProductDraft b = draft("nước suối", null, "VAT 10%", v(4, null, null, "1L", "8000", "11000"));

        ProductDraftChecker.Result result = checker.check(List.of(a, c, b), TODAY);

        assertEquals(1, result.valid().size());
        assertEquals(List.of("500ml", "1L"), result.valid().get(0).draft().variants().stream()
                .map(VariantDraft::variantName).toList());
        assertEquals(1, result.errors().size());
        assertEquals(c, result.errors().get(0).draft());
        assertTrue(result.errors().get(0).message().contains("khác đơn vị tính, nhóm hàng hoặc thuế"),
                result.errors().get(0).message());
    }

    @Test
    void check_trungTenKhongGopDuocVaThieuGiaNhap_baoCaHaiLoiMotLan() {
        ProductDraft first = draft("Nước suối", null, "VAT 10%", v(2, null, null, "500ml", "4000", "6000"));
        ProductDraft again = draft("Nước suối", null, "VAT 8%", v(5, null, null, "1L", null, "11000"));

        ProductDraftChecker.Result result = checker.check(List.of(first, again), TODAY);

        assertEquals(1, result.valid().size());
        String message = result.errors().get(0).message();
        assertTrue(message.contains("khác đơn vị tính, nhóm hàng hoặc thuế"), message);
        assertTrue(message.contains("Dòng 5: thiếu giá nhập"), message);
    }

    @Test
    void check_haiBanNhapCungTenKhacThue_khongGopBaoRo() {
        ProductDraft first = draft("Nước suối", null, "VAT 8%", v(2, null, null, "500ml", "4000", "6000"));
        ProductDraft again = draft("Nước suối", null, "VAT 10%", v(5, null, null, "1L", "8000", "11000"));

        ProductDraftChecker.Result result = checker.check(List.of(first, again), TODAY);

        assertEquals(1, result.valid().size());
        assertEquals(1, result.errors().size());
        assertEquals(again, result.errors().get(0).draft());
        assertTrue(result.errors().get(0).message().contains("khác đơn vị tính, nhóm hàng hoặc thuế"),
                result.errors().get(0).message());
    }

    @Test
    void check_loiTraKemBanNhapDeSuaTiep() {
        ProductDraft broken = draft("Gạo", null, "KCT", v(2, null, null, "5kg", "1", "2"));

        ProductImportErrorRow error = checker.check(List.of(broken), TODAY).errors().get(0);

        assertEquals(broken, error.draft());
    }

    @Test
    void check_baoDuMoiLoiCuaMotSanPham() {
        ProductDraft draft = new ProductDraft("Bánh quy bơ", null, "Bánh kẹo", " ", "KCT",
                List.of(v(3, null, null, "Hộp", null, "-1")));

        String message = onlyError(checker.check(List.of(draft), TODAY));

        List<String> parts = List.of("Đã có sản phẩm cùng tên", "Thiếu đơn vị tính", "Không có nhóm hàng 'Bánh kẹo'",
                "Không có mức thuế 'KCT'", "Dòng 3: thiếu giá nhập", "Dòng 3: giá bán không được âm");
        int last = -1;
        for (String part : parts) {
            int at = message.indexOf(part);
            assertTrue(at > last, "thiếu hoặc sai thứ tự: " + part + " trong " + message);
            last = at;
        }
    }

    @Test
    void check_khongTenKhongBienThe_motCauBaoKhongLoi() {
        // "VAT 8%" khớp đúng tên; ghi "8" thì vướng câu "Có nhiều mức thuế 8%" vì setUp có cả "VAT 8% cũ"
        ProductDraft empty = new ProductDraft(null, null, null, "chai", "VAT 8%", List.of());

        assertEquals("Thiếu tên sản phẩm; Sản phẩm phải có ít nhất một biến thể",
                onlyError(checker.check(List.of(empty), TODAY)));
    }
}
