package com.smallbizmanager.backend.service.productimport;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyList;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import java.util.Collections;
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.function.Supplier;
import java.util.stream.IntStream;

import org.apache.poi.ss.usermodel.Sheet;
import org.apache.poi.ss.usermodel.Workbook;
import org.apache.poi.ss.usermodel.WorkbookFactory;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.http.HttpStatus;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.mock.web.MockMultipartFile;

import com.smallbizmanager.backend.dto.request.CreateProductRequest;
import com.smallbizmanager.backend.dto.request.ProductDraft;
import com.smallbizmanager.backend.dto.request.ProductImportConfirmRequest;
import com.smallbizmanager.backend.dto.response.ProductImportErrorRow;
import com.smallbizmanager.backend.dto.response.ProductImportPreviewResponse;
import com.smallbizmanager.backend.dto.response.ProductImportResultResponse;
import com.smallbizmanager.backend.entity.Category;
import com.smallbizmanager.backend.entity.TaxCategory;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.CategoryRepository;
import com.smallbizmanager.backend.repository.ProductRepository;
import com.smallbizmanager.backend.repository.ProductVariantRepository;
import com.smallbizmanager.backend.repository.TaxCategoryRepository;
import com.smallbizmanager.backend.service.ProductService;
import com.smallbizmanager.backend.service.TaxCategoryValidator;
import com.smallbizmanager.backend.service.productimport.ProductDraftChecker.CheckedProduct;
import com.smallbizmanager.backend.util.CodeGenerator;

@ExtendWith(MockitoExtension.class)
class ProductImportServiceTest {

    static final LocalDate TODAY = LocalDate.of(2026, 11, 27);

    @Mock ProductImportReader reader;
    @Mock ProductImportColumns columns;
    @Mock AiProductExtractor extractor;
    @Mock ProductDraftChecker checker;
    @Mock ProductService productService;
    @Mock CodeGenerator codeGenerator;
    @Mock ProductVariantRepository productVariantRepository;
    @Mock ProductRepository productRepository;
    @Mock TaxCategoryRepository taxCategoryRepository;
    @Mock CategoryRepository categoryRepository;
    @Captor ArgumentCaptor<Predicate<String>> skuTaken;
    @Captor ArgumentCaptor<Supplier<Integer>> maxInDb;
    @Captor ArgumentCaptor<CreateProductRequest> requests;

    ProductImportService service;

    @BeforeEach
    void setUp() {
        Clock clock = Clock.fixed(Instant.parse("2026-11-27T03:00:00Z"), ZoneId.of("Asia/Ho_Chi_Minh"));
        service = new ProductImportService(reader, columns, extractor, checker, productService, codeGenerator, productVariantRepository,
                productRepository, taxCategoryRepository, new TaxCategoryValidator(taxCategoryRepository),
                categoryRepository, clock);
    }

    private static ProductDraft draft(String name, String sku) {
        return new ProductDraft(name, null, "Đồ uống", "chai", "VAT 8%", List.of(new ProductDraft.VariantDraft(
                2, sku, null, "Tiêu chuẩn", new BigDecimal("4000"), new BigDecimal("6000"), BigDecimal.ZERO)));
    }

    @Test
    void internalBarcode_ean13CoChuSoKiemTra() {
        assertEquals("2900000000018", ProductImportService.internalBarcode(1));
        assertEquals(13, ProductImportService.internalBarcode(123456789).length());
    }

    static final ColumnMapping FULL = new ColumnMapping(0, Map.of(ProductImportField.NAME, 0,
            ProductImportField.UNIT, 1, ProductImportField.TAX, 2, ProductImportField.COST_PRICE, 3,
            ProductImportField.SALE_PRICE, 4));

    @Test
    void preview_gopLoiDocVaLoiKiemTra_xepTheoDong() {
        MockMultipartFile file = new MockMultipartFile("file", "a.csv", "text/csv", new byte[] { 1 });
        ImportSheet sheet = new ImportSheet(List.of(), true);
        when(reader.open(file)).thenReturn(sheet);
        when(columns.resolve(sheet, null, null))
                .thenReturn(new ProductImportColumns.Resolved(FULL, ProductImportColumns.Source.HEADER));
        when(reader.rows(sheet, FULL)).thenReturn(List.of(
                new RawProductRow(2, "Nước suối", "", "chai", "", "8", "", "", "4000", "6000", "", ""),
                new RawProductRow(5, "", "", "chai", "", "8", "", "", "1", "2", "", "")));
        ProductDraft canonical = draft("Nước suối", null);
        when(checker.check(anyList(), eq(TODAY))).thenReturn(new ProductDraftChecker.Result(
                List.of(new CheckedProduct(canonical, 3L, null)),
                List.of(new ProductImportErrorRow(List.of(3), "Bánh", "Dòng 3: thiếu giá bán"))));

        ProductImportPreviewResponse preview = service.preview(file, null, null);

        assertEquals(List.of(canonical), preview.products());
        assertEquals(1, preview.productCount());
        assertEquals(1, preview.variantCount());
        assertEquals(2, preview.errorCount());
        assertEquals(List.of(3, 5), preview.errorRows().stream().map(e -> e.rowNumbers().get(0)).toList());
        assertNull(preview.columns());
    }

    @Test
    void preview_conThieuCot_chuaDocDong_traBangGhepCot() {
        MockMultipartFile file = new MockMultipartFile("file", "a.csv", "text/csv", new byte[] { 1 });
        ImportSheet sheet = new ImportSheet(List.of(
                new ImportSheet.Line(1, List.of("Tên SP", "Đơn vị", "VAT", "Giá"), Set.of()),
                new ImportSheet.Line(2, List.of("Nước", "chai", "8", "6000"), Set.of())), true);
        ColumnMapping partial = new ColumnMapping(0, Map.of(ProductImportField.NAME, 0, ProductImportField.UNIT, 1,
                ProductImportField.TAX, 2, ProductImportField.SALE_PRICE, 3));
        when(reader.open(file)).thenReturn(sheet);
        when(columns.resolve(sheet, null, null))
                .thenReturn(new ProductImportColumns.Resolved(partial, ProductImportColumns.Source.AI));

        ProductImportPreviewResponse preview = service.preview(file, null, null);

        assertEquals(List.of(), preview.products());
        assertEquals(0, preview.errorCount());
        assertEquals(List.of("Giá nhập"), preview.columns().missing());
        verify(reader, never()).rows(any(), any());
        verify(checker, never()).check(anyList(), any());
    }

    @Test
    @SuppressWarnings("unchecked")
    void confirm_tuSinhMaConTrong_boQuaMaGhiTayTrongFile() {
        ProductDraft auto = draft("Nước suối", null);
        ProductDraft manual = draft("Nước ngọt", "SP-00007");
        List<ProductDraft> products = List.of(auto, manual);
        when(checker.check(products, TODAY)).thenReturn(new ProductDraftChecker.Result(
                List.of(new CheckedProduct(auto, 3L, 7L), new CheckedProduct(manual, 3L, 7L)), List.of()));
        when(codeGenerator.nextCode(eq("product:sku:seq"), eq("SP-"), any(), any())).thenReturn("SP-00008");
        when(codeGenerator.nextCode(eq("product:barcode:seq"), any(Function.class), any(), any()))
                .thenReturn("2900000000018", "2900000000025");

        ProductImportResultResponse result = service.confirm(new ProductImportConfirmRequest(products), 9L);

        assertEquals(2, result.createdCount());
        assertEquals(0, result.skippedCount());
        verify(productService, times(2)).createProduct(requests.capture(), eq(List.of()), eq(9L));
        CreateProductRequest first = requests.getAllValues().get(0);
        assertEquals("SP-00008", first.createProductVariants().get(0).sku());
        assertEquals("2900000000018", first.createProductVariants().get(0).barcode());
        assertEquals(3L, first.productRequest().taxCategoryId());
        assertEquals(7L, first.productRequest().categoryId());
        assertEquals("SP-00007", requests.getAllValues().get(1).createProductVariants().get(0).sku());

        verify(codeGenerator).nextCode(eq("product:sku:seq"), eq("SP-"), any(), skuTaken.capture());
        assertTrue(skuTaken.getValue().test("SP-00007"));  // đã ghi tay ở dòng khác trong file
        verify(productVariantRepository, never()).existsBySku("SP-00007");
    }

    @Test
    void confirm_khoaNhapTruocKhiKiemTra_haiLanXacNhanKhongTaoTrung() {
        // bấm xác nhận lần hai (hết giờ chờ, hai tab): lần sau chờ lần trước xong rồi mới kiểm tra, nên thấy sản phẩm
        // lần trước đã tạo và báo trùng tên thay vì tạo lại
        ProductDraft auto = draft("Nước suối", null);
        when(checker.check(List.of(auto), TODAY)).thenReturn(new ProductDraftChecker.Result(List.of(), List.of()));

        service.confirm(new ProductImportConfirmRequest(List.of(auto)), 9L);

        InOrder order = inOrder(productRepository, checker);
        order.verify(productRepository).lockProductImport();
        order.verify(checker).check(List.of(auto), TODAY);
    }

    @Test
    void confirm_traLoiKiemTra_khongTaoSanPhamLoi() {
        ProductDraft bad = draft("Kẹo", null);
        when(checker.check(List.of(bad), TODAY)).thenReturn(new ProductDraftChecker.Result(List.of(),
                List.of(new ProductImportErrorRow(List.of(2), "Kẹo", "Dòng 2: thiếu giá bán"))));

        ProductImportResultResponse result = service.confirm(new ProductImportConfirmRequest(List.of(bad)), 9L);

        assertEquals(0, result.createdCount());
        assertEquals(1, result.skippedCount());
        verifyNoInteractions(productService, codeGenerator);
    }

    @Test
    void confirm_quaGioiHanDong_khongGhiGi() {
        List<ProductDraft.VariantDraft> many = IntStream.rangeClosed(1, ProductImportReader.MAX_ROWS + 1)
                .mapToObj(i -> new ProductDraft.VariantDraft(i, null, null, "BT " + i, BigDecimal.ONE, BigDecimal.ONE,
                        null))
                .toList();
        ProductDraft big = new ProductDraft("Hàng loạt", null, null, "cái", "VAT 8%", many);

        AppException e = assertThrows(AppException.class,
                () -> service.confirm(new ProductImportConfirmRequest(List.of(big)), 9L));

        assertEquals("TOO_MANY_ROWS", e.getCode());
        verifyNoInteractions(checker, productService);
    }

    @Test
    void confirm_quaGioiHanSanPham_khongGhiGi() {
        // sản phẩm không có biến thể không tính vào số dòng, vẫn phải chặn số sản phẩm
        List<ProductDraft> many = IntStream.rangeClosed(1, ProductImportReader.MAX_ROWS + 1)
                .mapToObj(i -> new ProductDraft("SP " + i, null, null, "cái", "VAT 8%", List.of()))
                .toList();

        AppException e = assertThrows(AppException.class,
                () -> service.confirm(new ProductImportConfirmRequest(many), 9L));

        assertEquals("TOO_MANY_ROWS", e.getCode());
        verifyNoInteractions(checker, productService);
    }

    @Test
    void confirm_loiLucGhi_baoTenSanPhamVaChuaTaoGi() {
        ProductDraft manual = draft("Nước ngọt", "SP-00007");
        when(checker.check(List.of(manual), TODAY)).thenReturn(new ProductDraftChecker.Result(
                List.of(new CheckedProduct(manual, 3L, 7L)), List.of()));
        when(codeGenerator.nextCode(eq("product:barcode:seq"), any(Function.class), any(), any()))
                .thenReturn("2900000000018");
        when(productService.createProduct(any(), any(), any()))
                .thenThrow(new AppException("SKU_EXISTS", "SKU đã tồn tại: SP-00007", HttpStatus.CONFLICT));

        AppException e = assertThrows(AppException.class,
                () -> service.confirm(new ProductImportConfirmRequest(List.of(manual)), 9L));

        assertEquals("SKU_EXISTS", e.getCode());
        assertEquals(HttpStatus.CONFLICT, e.getStatus());
        assertTrue(e.getMessage().contains("Nước ngọt"), e.getMessage());
        assertTrue(e.getMessage().contains("SKU đã tồn tại: SP-00007"), e.getMessage());
        assertTrue(e.getMessage().contains("Chưa tạo sản phẩm nào"), e.getMessage());
    }

    @Test
    @SuppressWarnings("unchecked")
    void confirm_maTuSinhDongBoTheoMaLonNhatTrongFile() {
        // file ghi tay SP-00060 và mã vạch nội bộ số 60 (chưa có trong DB): khi trùng liên tiếp, bộ sinh mã nhảy qua
        // số lớn nhất của cả DB lẫn file, không thử từng số tới hết 50 lần
        ProductDraft auto = draft("Nước suối", null);
        ProductDraft manual = new ProductDraft("Nước ngọt", null, "Đồ uống", "chai", "VAT 8%",
                List.of(new ProductDraft.VariantDraft(3, "SP-00060", ProductImportService.internalBarcode(60),
                        "Tiêu chuẩn", new BigDecimal("4000"), new BigDecimal("6000"), BigDecimal.ZERO)));
        List<ProductDraft> products = List.of(auto, manual);
        when(checker.check(products, TODAY)).thenReturn(new ProductDraftChecker.Result(
                List.of(new CheckedProduct(auto, 3L, 7L), new CheckedProduct(manual, 3L, 7L)), List.of()));
        when(codeGenerator.nextCode(eq("product:sku:seq"), eq("SP-"), any(), any())).thenReturn("SP-00061");
        when(codeGenerator.nextCode(eq("product:barcode:seq"), any(Function.class), any(), any()))
                .thenReturn(ProductImportService.internalBarcode(61));
        when(productVariantRepository.findMaxGeneratedSkuNumber()).thenReturn(3);
        when(productVariantRepository.findMaxGeneratedBarcodeNumber()).thenReturn(null);

        service.confirm(new ProductImportConfirmRequest(products), 9L);

        verify(codeGenerator).nextCode(eq("product:sku:seq"), eq("SP-"), maxInDb.capture(), any());
        assertEquals(60, maxInDb.getValue().get());
        verify(codeGenerator).nextCode(eq("product:barcode:seq"), any(Function.class), maxInDb.capture(), any());
        assertEquals(60, maxInDb.getValue().get());
    }

    @Test
    void buildTemplate_tieuDeDocLaiDuoc_huongDanCoThueVaNhom() throws Exception {
        TaxCategory vat8 = new TaxCategory();
        vat8.setName("VAT 8%");
        vat8.setRate(new BigDecimal("8"));
        vat8.setEffectiveFrom(LocalDate.of(2025, 7, 1));
        TaxCategory expired = new TaxCategory();
        expired.setName("VAT cũ");
        expired.setRate(new BigDecimal("10"));
        expired.setEffectiveFrom(LocalDate.of(2024, 1, 1));
        expired.setEffectiveTo(LocalDate.of(2025, 6, 30));
        when(taxCategoryRepository.findAll()).thenReturn(List.of(vat8, expired));
        Category drinks = new Category();
        drinks.setName("Đồ uống");
        drinks.setIsDeleted(false);
        when(categoryRepository.findAll()).thenReturn(List.of(drinks));

        try (Workbook wb = WorkbookFactory.create(new ByteArrayInputStream(service.buildTemplate()))) {
            Sheet sheet = wb.getSheet("SanPham");
            List<String> header = new ArrayList<>();
            sheet.getRow(0).forEach(cell -> header.add(cell.getStringCellValue()));
            assertEquals(ProductImportField.values().length, ColumnMapping.detect(List.of(header)).columns().size());
            assertEquals(0, sheet.getLastRowNum());  // không có dòng ví dụ để lỡ nhập vào

            StringBuilder guide = new StringBuilder();
            wb.getSheet("HuongDan").forEach(row -> row.forEach(cell -> guide.append(cell.getStringCellValue())
                    .append('\n')));
            assertTrue(guide.toString().contains("VAT 8%"));
            assertFalse(guide.toString().contains("VAT cũ"));
            assertTrue(guide.toString().contains("Đồ uống"));
        }
    }

    private static RawProductRow aiRow(String name) {
        return new RawProductRow(1, name, "", "chai", "", "8%", "", "", "4000", "", "", "", AiProductExtractor.NUMERIC);
    }

    @Test
    void preview_fileWord_aiDoc_loiKiemTraKemBanNhap() throws Exception {
        MockMultipartFile file = new MockMultipartFile("file", "bang-gia.docx", null, new byte[] { 'P', 'K', 3, 4, 9 });
        when(extractor.extract(eq(ProductImportFileType.DOCX), any(), any())).thenReturn(List.of(aiRow("Nước suối")));
        ProductDraft missingPrice = draft("Nước suối", null);
        when(checker.check(anyList(), eq(TODAY))).thenReturn(new ProductDraftChecker.Result(List.of(),
                List.of(new ProductImportErrorRow(List.of(1), "Nước suối", "Thiếu giá bán", missingPrice))));

        ProductImportPreviewResponse preview = service.preview(file, null, null);

        assertTrue(preview.extracted());
        assertNull(preview.columns());
        assertEquals(missingPrice, preview.errorRows().get(0).draft());
        verify(extractor).extract(ProductImportFileType.DOCX, file.getBytes(), null);
        verify(reader, never()).open(any());
        verify(columns, never()).resolve(any(), any(), any());
    }

    @Test
    void preview_markdownKhongPhaiUtf8_baoLuuLaiUtf8KhongNhacCsvExcel() {
        // file .md lưu bằng bảng mã cũ (Windows-1252, Latin-1): trước đây nhận câu của CSV "Excel chọn CSV UTF-8"
        MockMultipartFile file = new MockMultipartFile("file", "gia.md", null,
                "Giá bán 6.000".getBytes(StandardCharsets.ISO_8859_1));

        AppException e = assertThrows(AppException.class, () -> service.preview(file, null, null));

        assertEquals("INVALID_ENCODING", e.getCode());
        assertTrue(e.getMessage().contains(".md"), e.getMessage());
        assertTrue(e.getMessage().contains("UTF-8"), e.getMessage());
        assertFalse(e.getMessage().contains("CSV"), e.getMessage());
        verify(extractor, never()).extract(any(), any(), any());
    }

    @Test
    void preview_markdownUtf16_guiAiBangUtf8() {
        byte[] text = "Nước suối 6.000đ".getBytes(StandardCharsets.UTF_16LE);
        byte[] utf16 = new byte[text.length + 2];
        utf16[0] = (byte) 0xFF;
        utf16[1] = (byte) 0xFE;
        System.arraycopy(text, 0, utf16, 2, text.length);
        MockMultipartFile file = new MockMultipartFile("file", "gia.md", null, utf16);
        when(extractor.extract(any(), any(), any())).thenReturn(List.of(aiRow("Nước suối")));
        when(checker.check(anyList(), eq(TODAY))).thenReturn(new ProductDraftChecker.Result(List.of(), List.of()));

        service.preview(file, null, null);

        verify(extractor).extract(ProductImportFileType.MARKDOWN, "Nước suối 6.000đ".getBytes(StandardCharsets.UTF_8),
                null);
    }

    @Test
    void preview_txtKhongCoDongTieuDe_aiDoc_coTieuDeThiDocNhuCsv() {
        MockMultipartFile free = new MockMultipartFile("file", "ghi-chu.txt", "text/plain",
                "Nước suối Lavie chai 6.000đ".getBytes(StandardCharsets.UTF_8));
        when(reader.open(free)).thenReturn(new ImportSheet(
                List.of(new ImportSheet.Line(1, List.of("Nước suối Lavie chai 6.000đ"), Set.of())), true));
        when(extractor.enabled()).thenReturn(true);
        when(extractor.extract(any(), any(), any())).thenReturn(List.of(aiRow("Nước suối Lavie")));
        when(checker.check(anyList(), eq(TODAY))).thenReturn(new ProductDraftChecker.Result(List.of(), List.of()));

        assertTrue(service.preview(free, null, null).extracted());
        verify(extractor).extract(eq(ProductImportFileType.TXT), any(), any());

        MockMultipartFile table = new MockMultipartFile("file", "bang.txt", "text/plain",
                "Tên hàng\tĐVT".getBytes(StandardCharsets.UTF_8));
        ImportSheet sheet = new ImportSheet(List.of(new ImportSheet.Line(1,
                List.of("Tên hàng", "ĐVT", "Thuế", "Giá vốn", "Giá bán"), Set.of())), true);
        when(reader.open(table)).thenReturn(sheet);
        when(columns.resolve(sheet, null, null))
                .thenReturn(new ProductImportColumns.Resolved(FULL, ProductImportColumns.Source.HEADER));
        when(reader.rows(sheet, FULL)).thenReturn(List.of(
                new RawProductRow(2, "Nước suối", "", "chai", "", "8", "", "", "4000", "6000", "", "")));

        assertFalse(service.preview(table, null, null).extracted());
        verify(extractor, times(1)).extract(any(), any(), any());
    }

    @Test
    void preview_txtGoTayDongDauSanPhamGhiChu_aiDocNhuVanBan() {
        MockMultipartFile notes = new MockMultipartFile("file", "ghi-chu.txt", "text/plain",
                "Sản phẩm, Ghi chú\nNước suối Lavie 6.000đ, bán chạy".getBytes(StandardCharsets.UTF_8));
        when(reader.open(notes)).thenReturn(new ImportSheet(List.of(
                new ImportSheet.Line(1, List.of("Sản phẩm", "Ghi chú"), Set.of()),
                new ImportSheet.Line(2, List.of("Nước suối Lavie 6.000đ", "bán chạy"), Set.of())), true));
        when(extractor.enabled()).thenReturn(true);
        when(extractor.extract(any(), any(), any())).thenReturn(List.of(aiRow("Nước suối Lavie")));
        when(checker.check(anyList(), eq(TODAY))).thenReturn(new ProductDraftChecker.Result(List.of(), List.of()));

        assertTrue(service.preview(notes, null, null).extracted());
        verify(extractor).extract(eq(ProductImportFileType.TXT), any(), any());
        verify(columns, never()).resolve(any(), any(), any());
    }

    @Test
    void preview_tatCoAi_txtGoTay_baoCanBatAiThayCauThieuCot() {
        // trước 29/11: danh sách gõ tay nhận câu "Không tìm thấy cột: Tên hàng, ĐVT..." của bảng, người dùng không biết
        // file này cần AI đọc
        MockMultipartFile free = new MockMultipartFile("file", "ghi-chu.txt", "text/plain",
                "Nước suối Lavie chai 6.000đ".getBytes(StandardCharsets.UTF_8));
        ImportSheet sheet = new ImportSheet(
                List.of(new ImportSheet.Line(1, List.of("Nước suối Lavie chai 6.000đ"), Set.of())), true);
        when(reader.open(free)).thenReturn(sheet);
        when(extractor.enabled()).thenReturn(false);
        when(columns.resolve(sheet, null, null)).thenThrow(new AppException("MISSING_COLUMNS",
                "Không tìm thấy cột: Tên hàng, ĐVT", HttpStatus.BAD_REQUEST));

        AppException error = assertThrows(AppException.class, () -> service.preview(free, null, null));

        assertEquals("AI_IMPORT_DISABLED", error.getCode());
        assertEquals("Chưa bật đọc file bằng AI nên chưa đọc được danh sách gõ tay trong file .txt. Vui lòng dùng file "
                + "Excel/CSV (bấm Tải file mẫu)", error.getMessage());
        verify(extractor, never()).extract(any(), any(), any());
    }

    @Test
    void preview_tatCoAi_txtDangBangThieuCot_vanBaoThieuCotNhuExcel() {
        MockMultipartFile table = new MockMultipartFile("file", "bang-gia.txt", "text/plain",
                "Tên hàng|ĐVT|Đơn giá\nNước suối|chai|6000\nBánh quy|hộp|28000".getBytes(StandardCharsets.UTF_8));
        ImportSheet sheet = new ImportSheet(List.of(
                new ImportSheet.Line(1, List.of("Tên hàng", "ĐVT", "Đơn giá"), Set.of()),
                new ImportSheet.Line(2, List.of("Nước suối", "chai", "6000"), Set.of()),
                new ImportSheet.Line(3, List.of("Bánh quy", "hộp", "28000"), Set.of())), true);
        when(reader.open(table)).thenReturn(sheet);
        when(extractor.enabled()).thenReturn(false);
        when(columns.resolve(sheet, null, null)).thenThrow(new AppException("MISSING_COLUMNS",
                "Không tìm thấy cột: Thuế, Giá vốn", HttpStatus.BAD_REQUEST));

        AppException error = assertThrows(AppException.class, () -> service.preview(table, null, null));

        assertEquals("MISSING_COLUMNS", error.getCode());
    }

    @Test
    void importOptions_baoCoDocFileBangAiDangBatHayTat() {
        when(extractor.enabled()).thenReturn(false, true);

        assertFalse(service.importOptions().aiEnabled());
        assertTrue(service.importOptions().aiEnabled());
    }

    @Test
    void preview_txtBangCoDauTachKhopHaiCotKhongCotGia_diDuongBang() {
        // bảng .txt thật (mỗi dòng cùng số cột) chỉ khớp tên và ĐVT: đi đường bảng để ghép cột, không giới hạn 100 sản
        // phẩm như đường AI đọc văn bản
        MockMultipartFile table = new MockMultipartFile("file", "bang-gia.txt", "text/plain",
                "Tên hàng|ĐVT|Đơn giá\nNước suối|chai|6000\nBánh quy|hộp|28000".getBytes(StandardCharsets.UTF_8));
        ImportSheet sheet = new ImportSheet(List.of(
                new ImportSheet.Line(1, List.of("Tên hàng", "ĐVT", "Đơn giá"), Set.of()),
                new ImportSheet.Line(2, List.of("Nước suối", "chai", "6000"), Set.of()),
                new ImportSheet.Line(3, List.of("Bánh quy", "hộp", "28000"), Set.of())), true);
        when(reader.open(table)).thenReturn(sheet);
        when(extractor.enabled()).thenReturn(true);
        ColumnMapping partial = new ColumnMapping(0, Map.of(ProductImportField.NAME, 0, ProductImportField.UNIT, 1));
        when(columns.resolve(sheet, null, null))
                .thenReturn(new ProductImportColumns.Resolved(partial, ProductImportColumns.Source.HEADER));

        ProductImportPreviewResponse preview = service.preview(table, null, null);

        assertFalse(preview.extracted());
        verify(extractor, never()).extract(any(), any(), any());
    }

    @Test
    void check_kiemLaiBanDaSua_traKemBanNhapLoi_khongGhiDb() {
        ProductDraft fixed = draft("Nước suối", null);
        ProductDraft broken = new ProductDraft("Bánh quy", null, null, "hộp", "", List.of(new ProductDraft.VariantDraft(
                3, null, null, "Tiêu chuẩn", null, new BigDecimal("28000"), null)));
        when(checker.check(List.of(fixed, broken), TODAY)).thenReturn(new ProductDraftChecker.Result(
                List.of(new CheckedProduct(fixed, 3L, null)),
                List.of(new ProductImportErrorRow(List.of(3), "Bánh quy", "Thiếu thuế GTGT", broken))));

        ProductImportPreviewResponse checked = service.check(new ProductImportConfirmRequest(List.of(fixed, broken)));

        assertTrue(checked.extracted());
        assertEquals(List.of(fixed), checked.products());
        assertEquals(broken, checked.errorRows().get(0).draft());
        verify(productService, never()).createProduct(any(), any(), any());

        AppException tooMany = assertThrows(AppException.class, () -> service.check(new ProductImportConfirmRequest(
                Collections.nCopies(ProductImportReader.MAX_ROWS + 1, fixed))));
        assertEquals("TOO_MANY_ROWS", tooMany.getCode());
    }

    // review Đợt 3: AI đọc "hộp 7.000 / thùng 160.000" thành cùng tên khác đơn vị tính; lỗi gộp không có bản nháp nên
    // không sửa được trong bảng. File AI đọc thì tách thành sản phẩm riêng, tên kèm đơn vị (người dùng sửa tên được)
    @Test
    @SuppressWarnings("unchecked")
    void preview_fileAiDoc_cungTenKhacDonVi_tachThanhSanPhamRieng() {
        MockMultipartFile file = new MockMultipartFile("file", "gia.docx", null, new byte[] { 'P', 'K', 3, 4, 9 });
        when(extractor.extract(any(), any(), any())).thenReturn(List.of(
                new RawProductRow(1, "Sữa Vinamilk", "hộp 180ml", "hộp", "", "8%", "", "", "6000", "7000", "", "",
                        AiProductExtractor.NUMERIC),
                new RawProductRow(2, "Sữa Vinamilk", "thùng 48 hộp", "thùng", "", "8%", "", "", "300000", "320000",
                        "", "", AiProductExtractor.NUMERIC),
                new RawProductRow(3, "Nước suối", "500ml", "chai", "", "8%", "", "", "4000", "6000", "", "",
                        AiProductExtractor.NUMERIC),
                new RawProductRow(4, "Nước suối", "1,5L", "Chai", "", "8%", "", "", "8000", "11000", "", "",
                        AiProductExtractor.NUMERIC)));
        ArgumentCaptor<List<ProductDraft>> drafts = ArgumentCaptor.forClass(List.class);
        when(checker.check(drafts.capture(), eq(TODAY))).thenReturn(new ProductDraftChecker.Result(List.of(), List.of()));

        ProductImportPreviewResponse preview = service.preview(file, null, null);

        assertEquals(List.of("Sữa Vinamilk (hộp)", "Sữa Vinamilk (thùng)", "Nước suối"),
                drafts.getValue().stream().map(ProductDraft::name).toList());
        assertEquals(2, drafts.getValue().get(2).variants().size());
        assertTrue(preview.errorRows().isEmpty());
    }

    @Test
    void preview_anhChup_aiDocNhuFileVanBan() throws Exception {
        MockMultipartFile photo = new MockMultipartFile("file", "bang-gia.jpg", "image/jpeg",
                new byte[] { (byte) 0xFF, (byte) 0xD8, (byte) 0xFF, 9 });
        when(extractor.extract(eq(ProductImportFileType.JPEG), any(), any())).thenReturn(List.of(aiRow("Nước suối")));
        when(checker.check(anyList(), eq(TODAY))).thenReturn(new ProductDraftChecker.Result(List.of(), List.of()));

        assertTrue(service.preview(photo, null, null).extracted());
        verify(extractor).extract(ProductImportFileType.JPEG, photo.getBytes(), null);
        verify(reader, never()).open(any());
    }
}
