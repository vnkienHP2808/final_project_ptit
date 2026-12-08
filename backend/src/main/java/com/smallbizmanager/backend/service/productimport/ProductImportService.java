package com.smallbizmanager.backend.service.productimport;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.function.Function;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Collectors;

import org.apache.poi.ss.usermodel.CellStyle;
import org.apache.poi.ss.usermodel.Row;
import org.apache.poi.ss.usermodel.Sheet;
import org.apache.poi.ss.usermodel.Workbook;
import org.apache.poi.xssf.usermodel.XSSFWorkbook;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.multipart.MultipartFile;

import com.smallbizmanager.backend.dto.request.CreateProductRequest;
import com.smallbizmanager.backend.dto.request.ProductDraft;
import com.smallbizmanager.backend.dto.request.ProductImportConfirmRequest;
import com.smallbizmanager.backend.dto.response.ProductImportColumnsView;
import com.smallbizmanager.backend.dto.response.ProductImportErrorRow;
import com.smallbizmanager.backend.dto.response.ProductImportOptionsResponse;
import com.smallbizmanager.backend.dto.response.ProductImportPreviewResponse;
import com.smallbizmanager.backend.dto.response.ProductImportResultResponse;
import com.smallbizmanager.backend.entity.Category;
import com.smallbizmanager.backend.entity.TaxCategory;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.CategoryRepository;
import com.smallbizmanager.backend.repository.ProductRepository;
import com.smallbizmanager.backend.repository.ProductVariantRepository;
import com.smallbizmanager.backend.repository.TaxCategoryRepository;
import com.smallbizmanager.backend.security.CustomUserDetails;
import com.smallbizmanager.backend.service.ProductService;
import com.smallbizmanager.backend.service.TaxCategoryValidator;
import com.smallbizmanager.backend.service.productimport.ProductDraftChecker.CheckedProduct;
import com.smallbizmanager.backend.util.CodeGenerator;
import com.smallbizmanager.backend.util.ImportFileUtil;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// Nhập sản phẩm từ file (spec 2026-11-27-product-import §5): file mẫu, xem trước (không ghi DB), xác nhận tạo.
@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class ProductImportService {

    static final String SKU_PREFIX = "SP-";
    // dải 200–299 của GS1 dành cho mã nội bộ cửa hàng; dữ liệu demo dùng 299
    static final String BARCODE_PREFIX = "290";

    ProductImportReader reader;
    ProductImportColumns columns;
    AiProductExtractor extractor;
    ProductDraftChecker checker;
    ProductService productService;
    CodeGenerator codeGenerator;
    ProductVariantRepository productVariantRepository;
    ProductRepository productRepository;
    TaxCategoryRepository taxCategoryRepository;
    TaxCategoryValidator taxCategoryValidator;
    CategoryRepository categoryRepository;
    Clock businessClock;

    // sheet SanPham chỉ có tiêu đề (không có dòng ví dụ để lỡ nhập vào); sheet HuongDan có cách điền, mức thuế, nhóm
    @Transactional(readOnly = true)
    public byte[] buildTemplate() {
        LocalDate today = LocalDate.now(businessClock);
        List<String> taxes = taxCategoryRepository.findAll().stream()
                .filter(tax -> taxCategoryValidator.effectiveOn(tax, today))
                .sorted(Comparator.comparing(TaxCategory::getRate))
                .map(TaxCategory::getName)
                .toList();
        List<String> categories = categoryRepository.findAll().stream()
                .filter(category -> !Boolean.TRUE.equals(category.getIsDeleted()))
                .map(Category::getName)
                .sorted()
                .toList();
        try (Workbook wb = new XSSFWorkbook(); ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            Sheet sheet = wb.createSheet("SanPham");
            CellStyle text = wb.createCellStyle();
            text.setDataFormat(wb.createDataFormat().getFormat("@"));
            Row header = sheet.createRow(0);
            ProductImportField[] fields = ProductImportField.values();
            for (int i = 0; i < fields.length; i++) {
                header.createCell(i).setCellValue(fields[i].templateHeader());
                sheet.setColumnWidth(i, 18 * 256);
                if (fields[i] == ProductImportField.SKU || fields[i] == ProductImportField.BARCODE) {
                    sheet.setDefaultColumnStyle(i, text);  // giữ số 0 đầu của mã vạch
                }
            }
            Sheet guide = wb.createSheet("HuongDan");
            String[] lines = {
                "Mỗi dòng là một biến thể. Các dòng cùng Tên sản phẩm được gộp thành một sản phẩm nhiều biến thể.",
                "Cột có dấu * là bắt buộc. Tên biến thể để trống thì lấy \"" + ProductDraftGrouper.DEFAULT_VARIANT_NAME
                        + "\".",
                "SKU, Mã vạch để trống thì hệ thống tự sinh khi lưu.",
                "Thuế GTGT ghi đúng tên một mức thuế bên dưới, hoặc ghi số (8 nghĩa là 8%).",
                "Nhóm hàng ghi đúng tên một nhóm bên dưới, hoặc để trống.",
                "Mỗi lần nhập tối đa " + ProductImportReader.MAX_ROWS + " dòng."
            };
            int r = 0;
            for (String line : lines) {
                guide.createRow(r++).createCell(0).setCellValue(line);
            }
            r++;
            Row titles = guide.createRow(r++);
            titles.createCell(0).setCellValue("Mức thuế còn hiệu lực");
            titles.createCell(1).setCellValue("Nhóm hàng");
            for (int i = 0; i < Math.max(taxes.size(), categories.size()); i++) {
                Row row = guide.createRow(r++);
                if (i < taxes.size()) {
                    row.createCell(0).setCellValue(taxes.get(i));
                }
                if (i < categories.size()) {
                    row.createCell(1).setCellValue(categories.get(i));
                }
            }
            guide.setColumnWidth(0, 40 * 256);
            guide.setColumnWidth(1, 30 * 256);
            wb.write(out);
            return out.toByteArray();
        } catch (IOException e) {
            throw new AppException("TEMPLATE_FAILED", "Không tạo được file Excel mẫu",
                    HttpStatus.INTERNAL_SERVER_ERROR);
        }
    }

    // FE hỏi trước khi chọn file để mô tả đúng loại file đọc được (cờ ai.product-import.enabled)
    public ProductImportOptionsResponse importOptions() {
        return new ProductImportOptionsResponse(extractor.enabled());
    }

    // Không mở transaction ở đây: ghép cột bằng AI chờ tới 15 s, đọc file bằng AI tới 60 s. Phần đọc DB nằm trong
    // checker.check.
    public ProductImportPreviewResponse preview(MultipartFile file, String columnsJson, CustomUserDetails user) {
        byte[] bytes = bytesOf(file);
        ProductImportFileType type = ProductImportFileType.of(file.getOriginalFilename(), bytes);
        if (type.document()) {
            byte[] content = type == ProductImportFileType.MARKDOWN ? utf8(bytes) : bytes;
            return checked(extractor.extract(type, content, user), null, true);
        }
        ImportSheet sheet = reader.open(file);
        boolean firstTxtRead = type == ProductImportFileType.TXT && columnsJson == null;
        if (firstTxtRead && extractor.enabled() && typedList(sheet)) {
            // .txt không giống bảng (không có dòng tiêu đề Tên hàng, ĐVT, Giá bán..., không có cột tách đều): danh sách
            // gõ tay, để AI đọc như văn bản. Dòng đầu "Sản phẩm, Ghi chú" chỉ khớp tên và mô tả nên vẫn đi đường này
            return checked(extractor.extract(type, utf8(bytes), user), null, true);
        }
        ProductImportColumns.Resolved resolved;
        try {
            resolved = columns.resolve(sheet, columnsJson, user);
        } catch (AppException e) {
            // tắt cờ AI: danh sách gõ tay không có cột nào để báo thiếu; nói rõ file này cần AI đọc. Bảng .txt thiếu cột
            // vẫn nhận câu thiếu cột như Excel
            if (firstTxtRead && "MISSING_COLUMNS".equals(e.getCode()) && typedList(sheet)) {
                throw new AppException("AI_IMPORT_DISABLED", "Chưa bật đọc file bằng AI nên chưa đọc được danh sách gõ "
                        + "tay trong file .txt. Vui lòng dùng file Excel/CSV (bấm Tải file mẫu)", HttpStatus.BAD_REQUEST);
            }
            throw e;
        }
        ProductImportColumnsView view = ProductImportColumns.view(sheet, resolved);
        if (!resolved.mapping().missing().isEmpty()) {
            // còn trường bắt buộc chưa có cột: chưa đọc dòng nào, FE hiện bảng ghép cột để người dùng chọn
            return new ProductImportPreviewResponse(List.of(), List.of(), 0, 0, 0, view);
        }
        return checked(reader.rows(sheet, resolved.mapping()), view, false);
    }

    private static boolean typedList(ImportSheet sheet) {
        return !ColumnMapping.looksLikeTable(sheet.cells(0, ColumnMapping.HEADER_SCAN_ROWS));
    }

    // Đợt 3: kiểm lại bản người dùng đã sửa trong bảng xem trước (file AI đọc), chưa ghi DB. Lỗi trả kèm bản nháp để
    // sửa tiếp.
    public ProductImportPreviewResponse check(ProductImportConfirmRequest request) {
        requireWithinLimit(request);
        return response(request.products(), List.of(), null, true);
    }

    private ProductImportPreviewResponse checked(List<RawProductRow> rows, ProductImportColumnsView view,
            boolean extracted) {
        // file AI đọc: cùng tên khác đơn vị tính thì tách thành sản phẩm riêng để sửa được trong bảng
        List<RawProductRow> input = extracted ? ProductDraftGrouper.splitUnits(rows) : rows;
        ProductDraftGrouper.Result grouped = ProductDraftGrouper.group(input);
        return response(grouped.drafts(), grouped.errors(), view, extracted);
    }

    private ProductImportPreviewResponse response(List<ProductDraft> drafts, List<ProductImportErrorRow> earlier,
            ProductImportColumnsView view, boolean extracted) {
        ProductDraftChecker.Result checked = checker.check(drafts, LocalDate.now(businessClock));
        List<ProductDraft> products = checked.valid().stream().map(CheckedProduct::draft).toList();
        List<ProductImportErrorRow> errors = new ArrayList<>(earlier);
        errors.addAll(checked.errors());
        errors.sort(Comparator.comparing(error -> error.rowNumbers().isEmpty()
                ? Integer.MAX_VALUE
                : error.rowNumbers().get(0)));
        int variants = products.stream().mapToInt(product -> product.variants().size()).sum();
        return new ProductImportPreviewResponse(products, errors, products.size(), variants, errors.size(), view,
                extracted);
    }

    private static byte[] bytesOf(MultipartFile file) {
        if (file == null || file.isEmpty()) {
            throw new AppException("EMPTY_FILE", "Vui lòng chọn file để nhập", HttpStatus.BAD_REQUEST);
        }
        try {
            return file.getBytes();
        } catch (IOException e) {
            throw new AppException("INVALID_FILE_FORMAT", "Không đọc được file, vui lòng kiểm tra lại",
                    HttpStatus.BAD_REQUEST);
        }
    }

    // md/txt gửi AI bằng UTF-8: Java kiểm bảng mã như file CSV (UTF-8, UTF-16 có BOM; bảng mã khác thì báo lưu lại).
    // .txt sai bảng mã đã bị báo khi mở như bảng (câu của CSV/TXT); .md thì báo riêng, không nhắc Excel và CSV
    private static byte[] utf8(byte[] bytes) {
        try {
            return ImportFileUtil.decodeText(bytes).getBytes(StandardCharsets.UTF_8);
        } catch (AppException e) {
            if (!"INVALID_ENCODING".equals(e.getCode())) {
                throw e;
            }
            throw new AppException("INVALID_ENCODING", "File .md không phải UTF-8. Mở file bằng trình soạn thảo "
                    + "(VS Code, Notepad) rồi lưu lại với bảng mã UTF-8 và tải lên lại", HttpStatus.BAD_REQUEST);
        }
    }

    // sản phẩm không có biến thể không tính vào số dòng nên chặn cả số sản phẩm
    private static void requireWithinLimit(ProductImportConfirmRequest request) {
        int variantCount = request.products().stream()
                .filter(Objects::nonNull)
                .mapToInt(product -> product.variants() == null ? 0 : product.variants().size())
                .sum();
        if (variantCount > ProductImportReader.MAX_ROWS || request.products().size() > ProductImportReader.MAX_ROWS) {
            throw new AppException("TOO_MANY_ROWS",
                    "Mỗi lần nhập tối đa %d dòng".formatted(ProductImportReader.MAX_ROWS), HttpStatus.BAD_REQUEST);
        }
    }

    // Khóa, kiểm tra lại từ đầu rồi tạo các sản phẩm hợp lệ trong một transaction: lỗi lúc ghi (vd người khác vừa lấy
    // SKU) thì hủy cả lần xác nhận, không ghi dở dang. Khóa lấy trước khi kiểm tra để lần xác nhận thứ hai (cùng file)
    // thấy sản phẩm lần đầu đã tạo.
    @Transactional
    public ProductImportResultResponse confirm(ProductImportConfirmRequest request, Long uploaderId) {
        requireWithinLimit(request);
        productRepository.lockProductImport();
        ProductDraftChecker.Result checked = checker.check(request.products(), LocalDate.now(businessClock));
        List<CheckedProduct> valid = checked.valid();
        Set<String> skus = codesInFile(valid, ProductDraft.VariantDraft::sku);
        Set<String> barcodes = codesInFile(valid, ProductDraft.VariantDraft::barcode);
        FileCodes fileCodes = new FileCodes(skus, barcodes, maxNumber(skus, GENERATED_SKU),
                maxNumber(barcodes, GENERATED_BARCODE));
        for (CheckedProduct product : valid) {
            try {
                productService.createProduct(toCreateRequest(product, fileCodes), List.of(), uploaderId);
            } catch (AppException e) {
                // cả lần xác nhận bị hủy (một transaction): nói rõ sản phẩm nào và chưa có gì được tạo; FE thêm lời
                // nhắc xem trước lại
                throw new AppException(e.getCode(), "Sản phẩm \"%s\": %s. Chưa tạo sản phẩm nào."
                        .formatted(product.draft().name(), e.getMessage()), e.getStatus());
            }
        }
        return new ProductImportResultResponse(valid.size(), checked.errors().size(), checked.errors());
    }

    // mã ghi tay trong file (chưa lưu nên DB chưa thấy) và số thứ tự lớn nhất của chúng theo mẫu mã tự sinh
    private record FileCodes(Set<String> skus, Set<String> barcodes, int maxSku, int maxBarcode) {
    }

    private static final Pattern GENERATED_SKU = Pattern.compile("^" + SKU_PREFIX + "(\\d{1,9})$");
    private static final Pattern GENERATED_BARCODE = Pattern.compile("^" + BARCODE_PREFIX + "(\\d{9})\\d$");

    private static int maxNumber(Set<String> codes, Pattern generated) {
        return codes.stream()
                .map(generated::matcher)
                .filter(Matcher::matches)
                .mapToInt(m -> Integer.parseInt(m.group(1)))
                .max()
                .orElse(0);
    }

    // bộ sinh mã gặp trùng liên tiếp thì nhảy tới số lớn nhất này: lấy cả DB lẫn file để không thử từng số đã ghi tay
    private static Integer atLeast(Integer inDb, int inFile) {
        return Math.max(inDb == null ? 0 : inDb, inFile);
    }

    private CreateProductRequest toCreateRequest(CheckedProduct product, FileCodes fileCodes) {
        ProductDraft draft = product.draft();
        List<CreateProductRequest.CreateProductVariant> variants = draft.variants().stream()
                .map(variant -> new CreateProductRequest.CreateProductVariant(
                        variant.sku() != null ? variant.sku() : nextSku(fileCodes),
                        variant.barcode() != null ? variant.barcode() : nextBarcode(fileCodes),
                        variant.variantName(),
                        null,
                        variant.costPrice(),
                        variant.salePrice(),
                        variant.minimumStock()))
                .toList();
        return new CreateProductRequest(
                new CreateProductRequest.CreateProduct(draft.name(), draft.description(), product.categoryId(),
                        draft.unit(), product.taxCategoryId()),
                variants);
    }

    // mã tự sinh bỏ qua mã đã ghi tay ở dòng khác trong cùng file (chưa lưu nên DB chưa thấy)
    private String nextSku(FileCodes fileCodes) {
        return codeGenerator.nextCode("product:sku:seq", SKU_PREFIX,
                () -> atLeast(productVariantRepository.findMaxGeneratedSkuNumber(), fileCodes.maxSku()),
                sku -> fileCodes.skus().contains(sku) || productVariantRepository.existsBySku(sku));
    }

    private String nextBarcode(FileCodes fileCodes) {
        return codeGenerator.nextCode("product:barcode:seq", ProductImportService::internalBarcode,
                () -> atLeast(productVariantRepository.findMaxGeneratedBarcodeNumber(), fileCodes.maxBarcode()),
                code -> fileCodes.barcodes().contains(code) || productVariantRepository.existsByBarcode(code));
    }

    // EAN-13 nội bộ: 290 + 9 chữ số thứ tự + chữ số kiểm tra (trọng số 1,3 xen kẽ từ trái)
    static String internalBarcode(long seq) {
        String body = BARCODE_PREFIX + String.format("%09d", seq);
        int sum = 0;
        for (int i = 0; i < 12; i++) {
            int digit = body.charAt(i) - '0';
            sum += i % 2 == 0 ? digit : digit * 3;
        }
        return body + (10 - sum % 10) % 10;
    }

    private static Set<String> codesInFile(List<CheckedProduct> products,
            Function<ProductDraft.VariantDraft, String> field) {
        return products.stream()
                .flatMap(product -> product.draft().variants().stream())
                .map(field)
                .map(ImportFileUtil::emptyToNull)
                .filter(Objects::nonNull)
                .collect(Collectors.toSet());
    }
}
