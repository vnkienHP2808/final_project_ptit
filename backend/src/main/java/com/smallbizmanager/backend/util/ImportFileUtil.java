package com.smallbizmanager.backend.util;

import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.math.BigDecimal;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.function.BiFunction;
import java.util.regex.Pattern;

import org.apache.poi.ss.usermodel.Cell;
import org.apache.poi.ss.usermodel.CellType;
import org.apache.poi.ss.usermodel.DateUtil;
import org.apache.poi.ss.usermodel.Row;
import org.apache.poi.ss.usermodel.Sheet;
import org.apache.poi.ss.usermodel.Workbook;
import org.apache.poi.ss.usermodel.WorkbookFactory;
import org.springframework.http.HttpStatus;

import com.smallbizmanager.backend.exception.AppException;

// Đọc ô Excel/CSV/TXT khi nhập file: trả null nếu ô trống, ném AppException
// kèm số dòng nếu sai định dạng để bên gọi gom lỗi theo dòng
public final class ImportFileUtil {

    private ImportFileUtil() {
    }

    public static String cellString(Cell cell) {
        if (cell == null || cell.getCellType() == CellType.BLANK) {
            return "";
        }
        if (cell.getCellType() == CellType.NUMERIC) {
            if (DateUtil.isCellDateFormatted(cell)) {
                return cell.getLocalDateTimeCellValue().toLocalDate().toString();
            }
            double d = cell.getNumericCellValue();
            return d == Math.floor(d) ? String.valueOf((long) d) : String.valueOf(d);
        }
        return cell.toString().trim();
    }

    public static BigDecimal cellDecimal(Cell cell, String fieldName, int rowNumber) {
        if (cell == null || cell.getCellType() == CellType.BLANK || cellString(cell).isBlank()) {
            return null;
        }
        try {
            if (cell.getCellType() == CellType.NUMERIC && !DateUtil.isCellDateFormatted(cell)) {
                return BigDecimal.valueOf(cell.getNumericCellValue());
            }
            return new BigDecimal(cellString(cell).replace(",", "."));
        } catch (NumberFormatException e) {
            throw new AppException("INVALID_NUMBER",
                    "Dòng %d: %s không phải số".formatted(rowNumber, fieldName), HttpStatus.BAD_REQUEST);
        }
    }

    public static LocalDate cellDate(Cell cell, int rowNumber) {
        if (cell == null || cell.getCellType() == CellType.BLANK || cellString(cell).isBlank()) {
            return null;
        }
        if (cell.getCellType() == CellType.NUMERIC && DateUtil.isCellDateFormatted(cell)) {
            return cell.getLocalDateTimeCellValue().toLocalDate();
        }
        return parseDate(cellString(cell), rowNumber);
    }

    public static boolean isBlankRow(Row row) {
        for (int c = 0; c <= 5; c++) {
            Cell cell = row.getCell(c);
            if (cell != null && cell.getCellType() != CellType.BLANK && !cellString(cell).isBlank()) {
                return false;
            }
        }
        return true;
    }

    public static String stripBom(String text) {
        return text.startsWith("\uFEFF") ? text.substring(1) : text;
    }

    public static char detectDelimiter(String header) {
        int tabs = header.length() - header.replace("\t", "").length();
        int semis = header.length() - header.replace(";", "").length();
        int commas = header.length() - header.replace(",", "").length();
        if (tabs >= semis && tabs >= commas && tabs > 0) {
            return '\t';
        }
        if (semis >= commas && semis > 0) {
            return ';';
        }
        return ',';
    }

    public static String col(String[] cols, int index) {
        return index < cols.length ? cols[index].trim() : "";
    }

    public static String emptyToNull(String text) {
        return text == null || text.isBlank() ? null : text.trim();
    }

    public static boolean isBlankTextRow(String[] cols) {
        for (int i = 0; i <= 5; i++) {
            if (!col(cols, i).isBlank()) {
                return false;
            }
        }
        return true;
    }

    public static LocalDate parseDate(String text, int rowNumber) {
        try {
            return LocalDate.parse(text);
        } catch (Exception e) {
            try {
                return LocalDate.parse(text, DateTimeFormatter.ofPattern("dd/MM/yyyy"));
            } catch (Exception ex) {
                throw new AppException("INVALID_DATE",
                        "Dòng %d: ngày không hợp lệ (dùng yyyy-MM-dd)".formatted(rowNumber),
                        HttpStatus.BAD_REQUEST);
            }
        }
    }

    public static BigDecimal parseDecimal(String text, String fieldName, int rowNumber) {
        try {
            return new BigDecimal(text.replace(",", "."));
        } catch (NumberFormatException e) {
            throw new AppException("INVALID_NUMBER",
                    "Dòng %d: %s không phải số".formatted(rowNumber, fieldName), HttpStatus.BAD_REQUEST);
        }
    }

    // khung đọc sheet đầu của file excel: bỏ dòng tiêu đề + dòng trống,
    // mapper biến (dòng, số dòng) thành object của bên gọi
    public static <T> List<T> readExcel(InputStream in, BiFunction<Row, Integer, T> mapper) {
        List<T> rows = new ArrayList<>();
        try (Workbook wb = WorkbookFactory.create(in)) {
            Sheet sheet = wb.getSheetAt(0);
            for (int i = 1; i <= sheet.getLastRowNum(); i++) {
                Row row = sheet.getRow(i);
                if (row == null || isBlankRow(row)) {
                    continue;
                }
                rows.add(mapper.apply(row, i + 1));
            }
        } catch (AppException e) {
            throw e;
        } catch (Exception e) {
            throw new AppException("INVALID_FILE_FORMAT",
                    "File Excel không đọc được, vui lòng kiểm tra lại", HttpStatus.BAD_REQUEST);
        }
        return rows;
    }

    // khung đọc csv/txt: tự nhận dấu phân cách ở dòng tiêu đề,
    // mapper biến (mảng cột, số dòng) thành object của bên gọi
    public static <T> List<T> readText(InputStream in, BiFunction<String[], Integer, T> mapper) {
        List<T> rows = new ArrayList<>();
        try (BufferedReader br = new BufferedReader(new InputStreamReader(in, StandardCharsets.UTF_8))) {
            String header = br.readLine();
            if (header == null) {
                return rows;
            }
            char delimiter = detectDelimiter(stripBom(header));
            String line;
            int rowNumber = 1;
            while ((line = br.readLine()) != null) {
                rowNumber++;
                if (line.isBlank()) {
                    continue;
                }
                String[] cols = line.split(Pattern.quote(String.valueOf(delimiter)), -1);
                if (isBlankTextRow(cols)) {
                    continue;
                }
                rows.add(mapper.apply(cols, rowNumber));
            }
        } catch (AppException e) {
            throw e;
        } catch (Exception e) {
            throw new AppException("INVALID_FILE_FORMAT",
                    "Vui lòng upload file Excel (.xlsx, .xls) hoặc CSV (.csv, .txt)", HttpStatus.BAD_REQUEST);
        }
        return rows;
    }

    // ---------- nhập sản phẩm (spec 2026-11-27-product-import §5.2) ----------

    // phần nguyên bắt đầu bằng 1–9: "0,125" là số thập phân, không ai viết 125 là "0.125"
    private static final Pattern DOT_THOUSANDS = Pattern.compile("^-?[1-9]\\d{0,2}(\\.\\d{3})+$");
    private static final Pattern COMMA_THOUSANDS = Pattern.compile("^-?[1-9]\\d{0,2}(,\\d{3})+$");

    // "2.125" một mình là mơ hồ: 2125 theo cách viết Việt Nam, 2,125 theo cách viết dấu chấm thập phân.
    private static final Pattern ONE_DOT_GROUP = Pattern.compile("^-?[1-9]\\d{0,2}\\.\\d{3}$");
    // ô chỉ đọc được một cách: "12.5", "0.125", "3.14159", "1,234.5" là chấm thập phân;
    // "12,5", "0,125", "1.234,5", "1.200.000" là phẩy thập phân hoặc chấm hàng nghìn
    private static final Pattern POINT_DECIMAL_ONLY = Pattern.compile(
            "^-?(\\d+\\.(\\d{1,2}|\\d{4,})|0\\.\\d+|[1-9]\\d{0,2}(,\\d{3})+\\.\\d+)$");
    private static final Pattern COMMA_DECIMAL_ONLY = Pattern.compile(
            "^-?(\\d+,(\\d{1,2}|\\d{4,})|0,\\d+|[1-9]\\d{0,2}(\\.\\d{3})+,\\d+|[1-9]\\d{0,2}(\\.\\d{3}){2,})$");

    private static String amountText(String text) {
        return text.toLowerCase(Locale.ROOT)
                .replace("vnđ", "").replace("vnd", "").replace("đồng", "").replace("dong", "")
                .replace("đ", "").replace("₫", "")
                .replaceAll("[\\s\\u00A0]", "");
    }

    // Một file CSV viết số một kiểu. Có ô chỉ đọc được là chấm thập phân và không ô nào chỉ đọc được theo kiểu Việt Nam
    // thì dấu chấm trong file là thập phân. Không có ô nào phân định được thì giữ cách đọc Việt Nam.
    public static boolean pointIsDecimal(Iterable<String> texts) {
        boolean point = false;
        for (String text : texts) {
            if (text == null || text.isBlank()) {
                continue;
            }
            String s = amountText(text);
            if (COMMA_DECIMAL_ONLY.matcher(s).matches()) {
                return false;
            }
            point |= POINT_DECIMAL_ONLY.matcher(s).matches();
        }
        return point;
    }

    // Số gõ kiểu Việt Nam: "1.200.000", "1,200,000", "12.500,5", "120.000đ", "120000 VND", "120.000 đồng".
    // Nhóm 3 chữ số sau dấu chấm/phẩy là phân cách hàng nghìn ("1.500" = 1500); có cả hai dấu thì dấu sau cùng là thập phân.
    // "-" một mình là số 0 của định dạng Kế toán trong Excel.
    public static BigDecimal parseAmount(String text, String fieldName, int rowNumber) {
        return parseAmount(text, fieldName, rowNumber, false);
    }

    // pointIsDecimal: cả file đã cho thấy dấu chấm là dấu thập phân (pointIsDecimal(...)), nên "2.125" là 2,125
    public static BigDecimal parseAmount(String text, String fieldName, int rowNumber, boolean pointIsDecimal) {
        if (text == null || text.isBlank()) {
            return null;
        }
        String s = amountText(text);
        if (s.equals("-") || s.equals("–")) {
            return BigDecimal.ZERO;
        }
        boolean pointDecimal = pointIsDecimal && ONE_DOT_GROUP.matcher(s).matches();
        if (DOT_THOUSANDS.matcher(s).matches() && !pointDecimal) {
            s = s.replace(".", "");
        } else if (COMMA_THOUSANDS.matcher(s).matches()) {
            s = s.replace(",", "");
        } else if (s.contains(".") && s.contains(",")) {
            s = s.lastIndexOf(',') > s.lastIndexOf('.')
                    ? s.replace(".", "").replace(",", ".")
                    : s.replace(",", "");
        } else {
            s = s.replace(",", ".");
        }
        try {
            return new BigDecimal(s);
        } catch (NumberFormatException e) {
            throw new AppException("INVALID_NUMBER",
                    "Dòng %d: %s không phải số".formatted(rowNumber, fieldName), HttpStatus.BAD_REQUEST);
        }
    }

    // Giá trị hiển thị của ô: ô công thức lấy kết quả Excel đã lưu trong file, ô số định dạng % đổi ra phần trăm
    // (0.08 -> "8"), số không có đuôi ".0" hay dạng 1.2E7
    public static String cellValue(Cell cell) {
        if (cell == null) {
            return "";
        }
        CellType type = cell.getCellType() == CellType.FORMULA
                ? cell.getCachedFormulaResultType()
                : cell.getCellType();
        return switch (type) {
            case NUMERIC -> numericText(cell);
            case STRING -> cell.getStringCellValue().trim();
            case BOOLEAN -> String.valueOf(cell.getBooleanCellValue());
            default -> "";
        };
    }

    // ô số thật (kể cả ô công thức ra số), không phải ngày: cellValue trả dạng máy "2.125" = hai phẩy một hai lăm,
    // nên bên gọi đọc thẳng bằng BigDecimal, không áp quy tắc hàng nghìn của parseAmount
    public static boolean isNumericCell(Cell cell) {
        if (cell == null) {
            return false;
        }
        CellType type = cell.getCellType() == CellType.FORMULA
                ? cell.getCachedFormulaResultType()
                : cell.getCellType();
        return type == CellType.NUMERIC && !DateUtil.isCellDateFormatted(cell);
    }

    private static String numericText(Cell cell) {
        if (DateUtil.isCellDateFormatted(cell)) {
            return cell.getLocalDateTimeCellValue().toLocalDate().toString();
        }
        BigDecimal value = BigDecimal.valueOf(cell.getNumericCellValue());
        String format = cell.getCellStyle() == null ? null : cell.getCellStyle().getDataFormatString();
        if (format != null && format.contains("%")) {
            value = value.movePointRight(2);
        }
        return value.stripTrailingZeros().toPlainString();
    }

    // csv/txt: UTF-8 (có/không BOM), UTF-16 có BOM ("Unicode Text" của Excel); bảng mã khác thì báo lưu lại bằng UTF-8
    public static String decodeText(byte[] bytes) {
        String text;
        if (startsWith(bytes, 0xFF, 0xFE)) {
            text = new String(bytes, 2, bytes.length - 2, StandardCharsets.UTF_16LE);
        } else if (startsWith(bytes, 0xFE, 0xFF)) {
            text = new String(bytes, 2, bytes.length - 2, StandardCharsets.UTF_16BE);
        } else {
            int offset = startsWith(bytes, 0xEF, 0xBB, 0xBF) ? 3 : 0;
            try {
                text = StandardCharsets.UTF_8.newDecoder()
                        .onMalformedInput(CodingErrorAction.REPORT)
                        .onUnmappableCharacter(CodingErrorAction.REPORT)
                        .decode(ByteBuffer.wrap(bytes, offset, bytes.length - offset))
                        .toString();
            } catch (CharacterCodingException e) {
                throw new AppException("INVALID_ENCODING",
                        "File CSV/TXT không phải UTF-8. Trong Excel chọn Lưu thành → \"CSV UTF-8\" rồi tải lên lại",
                        HttpStatus.BAD_REQUEST);
            }
        }
        return Normalizer.normalize(text, Normalizer.Form.NFC);
    }

    private static boolean startsWith(byte[] bytes, int... prefix) {
        if (bytes.length < prefix.length) {
            return false;
        }
        for (int i = 0; i < prefix.length; i++) {
            if ((bytes[i] & 0xFF) != prefix[i]) {
                return false;
            }
        }
        return true;
    }

    // tách nội dung csv thành từng dòng như Excel thấy: xuống dòng trong ô có ngoặc kép (Alt+Enter) thuộc về ô đó, không
    // mở dòng mới; \r\n trong ô đổi thành \n. Ngoặc kép chỉ mở ô khi đứng đầu ô, như splitDelimited, nên ô thường có dấu "
    // (Ống 21" xanh) không nuốt các dòng sau.
    public static List<String> splitRecords(String text, char delimiter) {
        List<String> records = new ArrayList<>();
        StringBuilder current = new StringBuilder();
        boolean quoted = false;
        boolean cellStart = true;  // ô hiện tại mới có khoảng trắng
        for (int i = 0; i < text.length(); i++) {
            char c = text.charAt(i);
            boolean crlf = c == '\r' && i + 1 < text.length() && text.charAt(i + 1) == '\n';
            if (quoted) {
                if (c == '"' && i + 1 < text.length() && text.charAt(i + 1) == '"') {
                    current.append("\"\"");
                    i++;
                } else if (c == '"') {
                    quoted = false;
                    current.append(c);
                } else if (crlf) {
                    current.append('\n');
                    i++;
                } else {
                    current.append(c);
                }
            } else if (c == '\r' || c == '\n') {
                records.add(current.toString());
                current.setLength(0);
                cellStart = true;
                if (crlf) {
                    i++;
                }
            } else {
                if (c == '"' && cellStart) {
                    quoted = true;
                }
                if (c == delimiter) {
                    cellStart = true;
                } else if (!Character.isWhitespace(c)) {
                    cellStart = false;
                }
                current.append(c);
            }
        }
        records.add(current.toString());
        return records;
    }

    // tách một dòng csv: dấu phân cách trong ngoặc kép giữ nguyên, "" trong ngoặc kép là một dấu "
    public static List<String> splitDelimited(String line, char delimiter) {
        List<String> cols = new ArrayList<>();
        StringBuilder current = new StringBuilder();
        boolean quoted = false;
        for (int i = 0; i < line.length(); i++) {
            char c = line.charAt(i);
            if (quoted) {
                if (c == '"' && i + 1 < line.length() && line.charAt(i + 1) == '"') {
                    current.append('"');
                    i++;
                } else if (c == '"') {
                    quoted = false;
                } else {
                    current.append(c);
                }
            } else if (c == '"' && current.toString().isBlank()) {
                quoted = true;
                current.setLength(0);
            } else if (c == delimiter) {
                cols.add(current.toString().trim());
                current.setLength(0);
            } else {
                current.append(c);
            }
        }
        cols.add(current.toString().trim());
        return cols;
    }
}
