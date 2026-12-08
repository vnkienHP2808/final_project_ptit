package com.smallbizmanager.backend.service.productimport;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.function.Function;
import java.util.function.Supplier;
import java.util.stream.Collectors;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.request.ProductDraft;
import com.smallbizmanager.backend.dto.request.ProductDraft.VariantDraft;
import com.smallbizmanager.backend.dto.response.ProductImportErrorRow;
import com.smallbizmanager.backend.entity.Category;
import com.smallbizmanager.backend.entity.ProductVariant;
import com.smallbizmanager.backend.entity.TaxCategory;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.CategoryRepository;
import com.smallbizmanager.backend.repository.ProductRepository;
import com.smallbizmanager.backend.repository.ProductVariantRepository;
import com.smallbizmanager.backend.repository.TaxCategoryRepository;
import com.smallbizmanager.backend.service.TaxCategoryValidator;
import com.smallbizmanager.backend.util.ImportFileUtil;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// Kiểm tra sản phẩm nháp với quy tắc nhập và dữ liệu ERP (spec 2026-11-27-product-import §5.4). Chạy lúc xem trước và
// lại lúc xác nhận, vì FE có thể gửi bản đã sửa và dữ liệu ERP có thể đổi ở giữa. Mỗi lỗi bỏ cả sản phẩm đó.
@Component
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class ProductDraftChecker {

    static final BigDecimal MAX_MONEY = new BigDecimal("9999999999999.99");  // DECIMAL(15,2)
    static final BigDecimal MAX_STOCK = new BigDecimal("999999999999.999");  // DECIMAL(15,3)

    TaxCategoryRepository taxCategoryRepository;
    TaxCategoryValidator taxCategoryValidator;
    CategoryRepository categoryRepository;
    ProductRepository productRepository;
    ProductVariantRepository productVariantRepository;

    // sản phẩm qua kiểm tra, kèm id thuế và nhóm đã tra để xác nhận tạo ngay
    public record CheckedProduct(ProductDraft draft, Long taxCategoryId, Long categoryId) {
    }

    public record Result(List<CheckedProduct> valid, List<ProductImportErrorRow> errors) {
    }

    private record Context(List<TaxCategory> taxes, Map<String, Category> categories, Set<String> existingNames,
            Map<String, Long> skuCounts, Map<String, Long> barcodeCounts, Set<String> takenSkus,
            Set<String> takenBarcodes) {
    }

    @Transactional(readOnly = true)
    public Result check(List<ProductDraft> input, LocalDate today) {
        List<ProductDraft> given = input.stream().filter(Objects::nonNull).toList();
        List<VariantDraft> allVariants = given.stream().flatMap(draft -> variantsOf(draft).stream()).toList();
        Map<String, Long> skuCounts = counts(allVariants, VariantDraft::sku);
        Map<String, Long> barcodeCounts = counts(allVariants, VariantDraft::barcode);
        Context ctx = new Context(
                taxCategoryRepository.findAll().stream()
                        .filter(tax -> taxCategoryValidator.effectiveOn(tax, today))
                        .toList(),
                categoryRepository.findAll().stream()
                        .filter(category -> !Boolean.TRUE.equals(category.getIsDeleted()))
                        .collect(Collectors.toMap(category -> ProductImportText.nameKey(category.getName()),
                                category -> category, (first, second) -> first)),
                productRepository.findActiveNames().stream()
                        .map(ProductImportText::nameKey)
                        .collect(Collectors.toSet()),
                skuCounts,
                barcodeCounts,
                skuCounts.isEmpty() ? Set.of()
                        : productVariantRepository.findBySkuIn(skuCounts.keySet()).stream()
                                .map(ProductVariant::getSku).collect(Collectors.toSet()),
                barcodeCounts.isEmpty() ? Set.of()
                        : productVariantRepository.findByBarcodeIn(barcodeCounts.keySet()).stream()
                                .map(ProductVariant::getBarcode).collect(Collectors.toSet()));

        // bản nháp cùng tên (bảng sửa, Đợt 3) gộp thành một sản phẩm khi ĐVT, nhóm hàng, thuế giống nhau; thuế so
        // theo mức thuế đọc được, nên "10%" và "VAT 10%" là một
        List<ProductDraft> drafts = ProductDraftGrouper.mergeSameName(given,
                draft -> taxKey(draft.taxName(), ctx.taxes()));
        List<CheckedProduct> valid = new ArrayList<>();
        List<ProductImportErrorRow> errors = new ArrayList<>();
        // bản nháp cùng tên đã gộp ở mergeSameName; còn trùng là do khác đơn vị tính, nhóm hàng hoặc thuế: bản gặp đầu
        // giữ tên, các bản sau báo trùng cùng các lỗi khác của nó (checkOne)
        Set<String> batchNames = new HashSet<>();
        for (ProductDraft draft : drafts) {
            try {
                valid.add(checkOne(draft, ctx, batchNames));
            } catch (AppException e) {
                errors.add(new ProductImportErrorRow(rowNumbers(draft), draft.name(), e.getMessage(), draft));
            }
        }
        return new Result(valid, errors);
    }

    // batchNames: tên các bản nháp đã gặp trong lần kiểm này
    private CheckedProduct checkOne(ProductDraft draft, Context ctx, Set<String> batchNames) {
        Problems problems = new Problems();
        String name = problems.check(() -> {
            String value = required(draft.name(), "Thiếu tên sản phẩm");
            maxLength(value, 255, "Tên sản phẩm tối đa 255 ký tự");
            if (ctx.existingNames().contains(ProductImportText.nameKey(value))) {
                throw invalid("Đã có sản phẩm cùng tên. Thêm biến thể cho sản phẩm đó trong trang Sản phẩm");
            }
            if (!batchNames.add(ProductImportText.nameKey(value))) {
                throw invalid("Trùng tên với sản phẩm khác trong cùng lần nhập nhưng khác đơn vị tính, nhóm hàng "
                        + "hoặc thuế. Sửa cho giống để gộp thành biến thể, hoặc đổi tên");
            }
            return value;
        });
        String unit = problems.check(() -> {
            String value = required(draft.unit(), "Thiếu đơn vị tính");
            maxLength(value, 50, "Đơn vị tính tối đa 50 ký tự");
            return value;
        });
        String categoryName = ImportFileUtil.emptyToNull(draft.categoryName());
        Category category = categoryName == null ? null : problems.check(() -> {
            Category found = ctx.categories().get(ProductImportText.nameKey(categoryName));
            if (found == null) {
                throw invalid("Không có nhóm hàng '" + categoryName + "'. Tạo nhóm trước hoặc để trống");
            }
            return found;
        });
        TaxCategory tax = problems.check(() -> resolveTax(draft.taxName(), ctx.taxes()));
        List<VariantDraft> variants = variantsOf(draft);
        if (variants.isEmpty()) {
            problems.add("Sản phẩm phải có ít nhất một biến thể");
        }
        Set<String> variantNames = new HashSet<>();
        List<VariantDraft> checked = new ArrayList<>();
        for (VariantDraft variant : variants) {
            checked.add(checkVariant(variant, variantNames, ctx, problems));
        }
        problems.throwIfAny();
        ProductDraft canonical = new ProductDraft(name, ImportFileUtil.emptyToNull(draft.description()),
                category == null ? null : category.getName(), unit, tax.getName(), checked);
        return new CheckedProduct(canonical, tax.getId(), category == null ? null : category.getId());
    }

    // mỗi bước kiểm ghi lỗi vào problems rồi kiểm tiếp; thứ tự như cũ: tên biến thể, SKU, mã vạch, giá nhập, giá bán,
    // tồn tối thiểu
    private VariantDraft checkVariant(VariantDraft variant, Set<String> seenNames, Context ctx, Problems problems) {
        String given = ImportFileUtil.emptyToNull(variant.variantName());
        String variantName = given == null ? ProductDraftGrouper.DEFAULT_VARIANT_NAME : given;
        problems.run(() -> {
            maxLength(variantName, 255, at(variant, "tên biến thể tối đa 255 ký tự"));
            if (!seenNames.add(ProductImportText.nameKey(variantName))) {
                throw invalid(at(variant, "trùng tên biến thể '" + variantName + "'"));
            }
        });
        String sku = ImportFileUtil.emptyToNull(variant.sku());
        if (sku != null) {
            problems.run(() -> {
                maxLength(sku, 50, at(variant, "SKU tối đa 50 ký tự"));
                if (ctx.skuCounts().getOrDefault(sku, 0L) > 1) {
                    throw invalid(at(variant, "SKU '" + sku + "' lặp lại trong file"));
                }
                if (ctx.takenSkus().contains(sku)) {
                    throw invalid(at(variant, "SKU đã tồn tại: " + sku));
                }
            });
        }
        String barcode = ImportFileUtil.emptyToNull(variant.barcode());
        if (barcode != null) {
            problems.run(() -> {
                maxLength(barcode, 50, at(variant, "mã vạch tối đa 50 ký tự"));
                if (ctx.barcodeCounts().getOrDefault(barcode, 0L) > 1) {
                    throw invalid(at(variant, "mã vạch '" + barcode + "' lặp lại trong file"));
                }
                if (ctx.takenBarcodes().contains(barcode)) {
                    throw invalid(at(variant, "mã vạch đã tồn tại: " + barcode));
                }
            });
        }
        BigDecimal cost = problems.check(() -> bounded(requiredAmount(variant.costPrice(), variant, "giá nhập"),
                variant, "giá nhập", MAX_MONEY));
        BigDecimal sale = problems.check(() -> bounded(requiredAmount(variant.salePrice(), variant, "giá bán"),
                variant, "giá bán", MAX_MONEY));
        BigDecimal minimumStock = variant.minimumStock() == null
                ? BigDecimal.ZERO
                : problems.check(() -> bounded(variant.minimumStock(), variant, "tồn tối thiểu", MAX_STOCK));
        return new VariantDraft(variant.rowNumber(), sku, barcode, variantName, cost, sale, minimumStock);
    }

    // khóa so thuế khi gộp: tên chuẩn của mức thuế đọc được; không đọc được thì chữ người dùng ghi
    private static Object taxKey(String text, List<TaxCategory> taxes) {
        try {
            return "=" + ProductImportText.nameKey(resolveTax(text, taxes).getName());
        } catch (AppException e) {
            return "?" + ProductImportText.nameKey(text);
        }
    }

    // Tên mức thuế còn hiệu lực trước; không khớp tên thì đọc số ("8", "8%", "VAT 8%") và tìm mức có đúng thuế suất đó
    static TaxCategory resolveTax(String text, List<TaxCategory> taxes) {
        String value = ImportFileUtil.emptyToNull(text);
        if (value == null) {
            throw invalid("Thiếu thuế GTGT");
        }
        String key = ProductImportText.nameKey(value);
        for (TaxCategory tax : taxes) {
            if (ProductImportText.nameKey(tax.getName()).equals(key)) {
                return tax;
            }
        }
        BigDecimal rate = parseRate(value);
        List<TaxCategory> sameRate = rate == null ? List.of()
                : taxes.stream().filter(tax -> tax.getRate().compareTo(rate) == 0).toList();
        if (sameRate.size() == 1) {
            return sameRate.get(0);
        }
        if (sameRate.size() > 1) {
            throw invalid("Có nhiều mức thuế " + rate.stripTrailingZeros().toPlainString() + "%: "
                    + sameRate.stream().map(TaxCategory::getName).collect(Collectors.joining(", "))
                    + ". Ghi đúng tên mức thuế");
        }
        throw invalid("Không có mức thuế '" + value + "' còn hiệu lực. Dùng một trong: "
                + taxes.stream().sorted(Comparator.comparing(TaxCategory::getRate))
                        .map(TaxCategory::getName).collect(Collectors.joining(", ")));
    }

    static BigDecimal parseRate(String text) {
        String digits = text.replaceAll("[^0-9.,]", "").replace(',', '.');
        if (digits.isEmpty()) {
            return null;
        }
        try {
            return new BigDecimal(digits);
        } catch (NumberFormatException e) {
            return null;
        }
    }

    private static BigDecimal requiredAmount(BigDecimal value, VariantDraft variant, String label) {
        if (value == null) {
            throw invalid(at(variant, "thiếu " + label));
        }
        return value;
    }

    private static BigDecimal bounded(BigDecimal value, VariantDraft variant, String label, BigDecimal max) {
        if (value.signum() < 0) {
            throw invalid(at(variant, label + " không được âm"));
        }
        if (value.compareTo(max) > 0) {
            throw invalid(at(variant, label + " quá lớn"));
        }
        return value;
    }

    // "Dòng 5: thiếu giá bán"; bản nháp không có số dòng (AI ở các đợt sau) thì viết hoa chữ đầu
    private static String at(VariantDraft variant, String text) {
        if (variant.rowNumber() == null) {
            return Character.toUpperCase(text.charAt(0)) + text.substring(1);
        }
        return "Dòng " + variant.rowNumber() + ": " + text;
    }

    private static String required(String value, String message) {
        String trimmed = ImportFileUtil.emptyToNull(value);
        if (trimmed == null) {
            throw invalid(message);
        }
        return trimmed;
    }

    private static void maxLength(String value, int max, String message) {
        if (value.length() > max) {
            throw invalid(message);
        }
    }

    private static AppException invalid(String message) {
        return new AppException("IMPORT_INVALID", message, HttpStatus.BAD_REQUEST);
    }

    private static List<VariantDraft> variantsOf(ProductDraft draft) {
        return draft.variants() == null ? List.of() : draft.variants().stream().filter(Objects::nonNull).toList();
    }

    private static List<Integer> rowNumbers(ProductDraft draft) {
        return variantsOf(draft).stream().map(VariantDraft::rowNumber).filter(Objects::nonNull).toList();
    }

    private static Map<String, Long> counts(List<VariantDraft> variants, Function<VariantDraft, String> field) {
        return variants.stream()
                .map(field)
                .map(ImportFileUtil::emptyToNull)
                .filter(Objects::nonNull)
                .collect(Collectors.groupingBy(value -> value, Collectors.counting()));
    }

    // Gom mọi lỗi của một sản phẩm để báo một lần: bảng giá thiếu cả thuế và giá nhập trước đây phải kiểm lại hai lần
    private static final class Problems {
        private final List<String> messages = new ArrayList<>();

        <T> T check(Supplier<T> step) {
            try {
                return step.get();
            } catch (AppException e) {
                messages.add(e.getMessage());
                return null;
            }
        }

        void run(Runnable step) {
            check(() -> {
                step.run();
                return null;
            });
        }

        void add(String message) {
            messages.add(message);
        }

        void throwIfAny() {
            if (!messages.isEmpty()) {
                throw invalid(String.join("; ", messages));
            }
        }
    }
}
