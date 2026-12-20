package com.smallbizmanager.backend.service.productimport;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.text.Normalizer;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Pattern;

import org.apache.poi.ss.usermodel.Cell;
import org.apache.poi.ss.usermodel.CellType;
import org.apache.poi.ss.usermodel.FormulaEvaluator;
import org.apache.poi.ss.usermodel.Row;
import org.apache.poi.ss.usermodel.Sheet;
import org.apache.poi.ss.usermodel.Workbook;
import org.apache.poi.ss.usermodel.WorkbookFactory;
import org.apache.poi.xssf.usermodel.XSSFCell;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import org.springframework.web.multipart.MultipartFile;

import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.util.ImportFileUtil;

// Đọc file Excel/CSV thành các dòng sản phẩm (spec 2026-11-27-product-import §5.1–5.2). Không ghi DB, không giữ file.
@Component
public class ProductImportReader {

    public static final int MAX_ROWS = 500;
    public static final int MAX_COLUMNS = 50;

    // Đợt 1: nhận cột theo tên, thiếu cột thì báo lỗi
    public List<RawProductRow> read(MultipartFile file) {
        ImportSheet sheet = open(file);
        return rows(sheet, ColumnMapping.detect(sheet.cells(0, ColumnMapping.HEADER_SCAN_ROWS)));
    }

    // đọc mọi dòng của file (Excel: sheet đầu tiên), chưa nhận cột
    public ImportSheet open(MultipartFile file) {
        if (file == null || file.isEmpty()) {
            throw new AppException("EMPTY_FILE", "Vui lòng chọn file để nhập", HttpStatus.BAD_REQUEST);
        }
        String name = file.getOriginalFilename() == null ? "" : file.getOriginalFilename().toLowerCase(Locale.ROOT);
        byte[] bytes;
        try {
            bytes = file.getBytes();
        } catch (IOException e) {
            throw new AppException("INVALID_FILE_FORMAT",
                    "Không đọc được file, vui lòng kiểm tra lại", HttpStatus.BAD_REQUEST);
        }
        if (name.endsWith(".xlsx") || name.endsWith(".xls")) {
            return new ImportSheet(excelLines(bytes), false);
        }
        if (name.endsWith(".csv") || name.endsWith(".txt")) {
            return new ImportSheet(textLines(bytes), true);
        }
        throw new AppException("INVALID_FILE_FORMAT",
                "Vui lòng tải file Excel (.xlsx, .xls) hoặc CSV (.csv, .txt)", HttpStatus.BAD_REQUEST);
    }

    // các dòng dữ liệu dưới dòng tiêu đề theo cột đã chọn
    public List<RawProductRow> rows(ImportSheet sheet, ColumnMapping mapping) {
        List<ImportSheet.Line> lines = sheet.lines();
        List<RawProductRow> rows = new ArrayList<>();
        for (int i = mapping.headerIndex() + 1; i < lines.size(); i++) {
            ImportSheet.Line line = lines.get(i);
            if (line.cells().stream().allMatch(String::isBlank)) {
                continue;
            }
            rows.add(RawProductRow.of(line.number(), line.cells(), mapping, line.numericColumns()));
        }
        if (rows.isEmpty()) {
            throw new AppException("EMPTY_FILE",
                    "File không có dòng sản phẩm nào dưới dòng tiêu đề", HttpStatus.BAD_REQUEST);
        }
        if (rows.size() > MAX_ROWS) {
            throw new AppException("TOO_MANY_ROWS",
                    "File có %d dòng sản phẩm, mỗi lần nhập tối đa %d dòng".formatted(rows.size(), MAX_ROWS),
                    HttpStatus.BAD_REQUEST);
        }
        if (sheet.text()) {
            rejectReplacedLetters(rows);
        }
        return rows;
    }

    // sheet đầu tiên; chỉ duyệt các dòng có trong file nên khoảng trống ở giữa sheet không tốn bộ nhớ
    private List<ImportSheet.Line> excelLines(byte[] bytes) {
        List<ImportSheet.Line> lines = new ArrayList<>();
        try (Workbook wb = WorkbookFactory.create(new ByteArrayInputStream(bytes))) {
            Sheet sheet = wb.getSheetAt(0);
            FormulaEvaluator evaluator = null;
            for (Row row : sheet) {
                int width = Math.min(Math.max(row.getLastCellNum(), 0), MAX_COLUMNS);
                List<String> cells = new ArrayList<>(width);
                Set<Integer> numeric = new HashSet<>();
                for (int c = 0; c < width; c++) {
                    Cell cell = row.getCell(c);
                    if (missingCachedResult(cell)) {
                        evaluator = evaluator == null ? wb.getCreationHelper().createFormulaEvaluator() : evaluator;
                        calculate(cell, evaluator);
                    }
                    cells.add(Normalizer.normalize(ImportFileUtil.cellValue(cell), Normalizer.Form.NFC));
                    if (ImportFileUtil.isNumericCell(cell)) {
                        numeric.add(c);
                    }
                }
                lines.add(new ImportSheet.Line(row.getRowNum() + 1, cells, numeric));
            }
        } catch (AppException e) {
            throw e;
        } catch (Exception e) {
            throw new AppException("INVALID_FILE_FORMAT",
                    "File Excel không đọc được, vui lòng kiểm tra lại", HttpStatus.BAD_REQUEST);
        }
        return lines;
    }

    // Excel luôn lưu kết quả công thức; file do script tạo (openpyxl...) thì không, POI khi đó đọc ra 0. Ô như vậy được tính
    // lại ngay khi đọc, không đọc kết quả cũ.
    private static boolean missingCachedResult(Cell cell) {
        return cell instanceof XSSFCell xssf
                && cell.getCellType() == CellType.FORMULA
                && (!xssf.getCTCell().isSetV() || xssf.getCTCell().getV().isEmpty());
    }

    private static void calculate(Cell cell, FormulaEvaluator evaluator) {
        try {
            evaluator.evaluateFormulaCell(cell);
        } catch (RuntimeException e) {
            throw new AppException("FORMULA_NOT_CALCULATED", ("Dòng %d: ô %s là công thức chưa có kết quả và không tính "
                    + "được. Mở file bằng Excel rồi lưu lại").formatted(cell.getRowIndex() + 1,
                            cell.getAddress().formatAsString()), HttpStatus.BAD_REQUEST);
        }
    }

    // csv/txt: dấu phân cách đoán theo 10 dòng đầu (dòng tiêu đề có thể không phải dòng 1); số dòng đếm như Excel mở
    // file, ô có xuống dòng bên trong vẫn là một dòng
    private List<ImportSheet.Line> textLines(byte[] bytes) {
        String text = ImportFileUtil.decodeText(bytes);
        String[] naive = text.split("\\r?\\n|\\r", ColumnMapping.HEADER_SCAN_ROWS + 1);
        String head = String.join("\n",
                Arrays.asList(naive).subList(0, Math.min(naive.length, ColumnMapping.HEADER_SCAN_ROWS)));
        char delimiter = ImportFileUtil.detectDelimiter(head);
        List<String> records = ImportFileUtil.splitRecords(text, delimiter);
        List<ImportSheet.Line> lines = new ArrayList<>(records.size());
        for (int i = 0; i < records.size(); i++) {
            List<String> cells = ImportFileUtil.splitDelimited(records.get(i), delimiter);
            // cắt như Excel: AI chỉ nhận tối đa MAX_COLUMNS ô mỗi dòng
            lines.add(new ImportSheet.Line(i + 1, cells.size() > MAX_COLUMNS ? cells.subList(0, MAX_COLUMNS) : cells,
                    Set.of()));
        }
        return lines;
    }

    // Excel máy không phải tiếng Việt lưu "CSV" thường thay chữ có dấu ngoài bảng mã bằng "?" ("N??c su?i"); file khi đó
    // toàn ASCII nên kiểm UTF-8 không bắt được. Chỉ xét cột tên/đơn vị/nhóm, nơi chữ liền sau dấu ? không có lý do hợp lệ
    // (mô tả có thể chứa đường dẫn "sp?id=1").
    private static final Pattern REPLACED_LETTER = Pattern.compile("\\p{L}\\?|\\?\\p{L}");

    private static void rejectReplacedLetters(List<RawProductRow> rows) {
        for (RawProductRow row : rows) {
            for (String text : List.of(row.name(), row.variantName(), row.unit(), row.category())) {
                if (text != null && REPLACED_LETTER.matcher(text).find()) {
                    throw new AppException("INVALID_ENCODING", ("Dòng %d: \"%s\" có dấu ? thay chữ có dấu, file CSV bị "
                            + "lưu sai bảng mã. Trong Excel chọn Lưu thành → \"CSV UTF-8\" rồi tải lên lại")
                            .formatted(row.rowNumber(), text), HttpStatus.BAD_REQUEST);
                }
            }
        }
    }
}
