package com.smallbizmanager.backend.service.productimport;

import java.nio.charset.StandardCharsets;
import java.util.Locale;

import org.springframework.http.HttpStatus;

import com.smallbizmanager.backend.exception.AppException;

// Loại file nhập (spec 2026-11-27-product-import §5.1, §7): nhìn đuôi rồi kiểm nội dung đầu file, vì file .exe đổi đuôi
// thành .pdf vẫn tải lên được. Excel/CSV/TXT tối đa 1 MB (POI đọc cả file vào bộ nhớ); md, docx, PDF, ảnh tối đa 10 MB,
// AI đọc (ảnh và PDF scan: Đợt 4, §8). Ảnh chọn loại theo nội dung, không theo đuôi (.jfif là JPEG).
public enum ProductImportFileType {
    EXCEL(false, "Excel"),
    CSV(false, "CSV"),
    TXT(false, "văn bản (.txt)"),
    MARKDOWN(true, "Markdown (.md)"),
    DOCX(true, "Word (.docx)"),
    PDF(true, "PDF"),
    JPEG(true, "ảnh JPG"),
    PNG(true, "ảnh PNG");

    public static final long SHEET_MAX_BYTES = 1024L * 1024;
    public static final long DOCUMENT_MAX_BYTES = 10L * 1024 * 1024;
    // chuẩn PDF cho phép "%PDF-" nằm trong 1024 byte đầu
    private static final int PDF_HEADER_WINDOW = 1024;
    private static final byte[] PDF_MAGIC = "%PDF-".getBytes(StandardCharsets.US_ASCII);
    private static final byte[] PNG_MAGIC = { (byte) 0x89, 'P', 'N', 'G', '\r', '\n', 0x1A, '\n' };

    private final boolean document;
    private final String label;

    ProductImportFileType(boolean document, String label) {
        this.document = document;
        this.label = label;
    }

    // md, docx, PDF (Đợt 3), ảnh .jpg/.png (Đợt 4): AI đọc ra dòng sản phẩm
    public boolean document() {
        return document;
    }

    public static ProductImportFileType of(String filename, byte[] bytes) {
        ProductImportFileType type = byName(filename == null ? "" : filename.toLowerCase(Locale.ROOT));
        if (bytes.length > (type.document ? DOCUMENT_MAX_BYTES : SHEET_MAX_BYTES)) {
            throw new AppException("FILE_TOO_LARGE", type.document
                    ? "File .md, .docx, PDF, ảnh tối đa 10 MB"
                    : "File Excel/CSV tối đa 1 MB. File lớn hơn vui lòng tách thành nhiều file",
                    HttpStatus.BAD_REQUEST);
        }
        if (type == JPEG || type == PNG) {
            // điện thoại, Zalo, Chrome hay lưu sai đuôi (PNG thành .jpg, JPEG thành .jfif): chọn loại theo nội dung
            return imageByContent(bytes);
        }
        if (!type.matches(bytes)) {
            throw new AppException("INVALID_FILE_FORMAT",
                    "Nội dung file không đúng định dạng %s, vui lòng kiểm tra lại".formatted(type.label),
                    HttpStatus.BAD_REQUEST);
        }
        return type;
    }

    private static ProductImportFileType byName(String name) {
        if (name.endsWith(".xlsx") || name.endsWith(".xls")) {
            return EXCEL;
        }
        if (name.endsWith(".csv")) {
            return CSV;
        }
        if (name.endsWith(".txt")) {
            return TXT;
        }
        if (name.endsWith(".md")) {
            return MARKDOWN;
        }
        if (name.endsWith(".docx")) {
            return DOCX;
        }
        if (name.endsWith(".pdf")) {
            return PDF;
        }
        if (name.endsWith(".jpg") || name.endsWith(".jpeg") || name.endsWith(".jfif")) {
            return JPEG;
        }
        if (name.endsWith(".png")) {
            return PNG;
        }
        if (name.endsWith(".heic") || name.endsWith(".heif")) {
            throw new AppException("INVALID_FILE_FORMAT",
                    "Ảnh HEIC (iPhone) chưa đọc được. Trên điện thoại chọn chia sẻ ảnh dạng JPG, hoặc chụp màn hình ảnh "
                            + "đó rồi tải lên",
                    HttpStatus.BAD_REQUEST);
        }
        if (name.endsWith(".doc")) {
            throw new AppException("INVALID_FILE_FORMAT",
                    "File Word cũ (.doc) chưa đọc được. Trong Word chọn Lưu thành → Word Document (.docx) rồi tải lên lại",
                    HttpStatus.BAD_REQUEST);
        }
        throw new AppException("INVALID_FILE_FORMAT",
                "Vui lòng tải file Excel (.xlsx, .xls), CSV (.csv, .txt), Markdown (.md), Word (.docx), PDF hoặc ảnh "
                        + "(.jpg, .png)",
                HttpStatus.BAD_REQUEST);
    }

    private static ProductImportFileType imageByContent(byte[] bytes) {
        if (PNG.matches(bytes)) {
            return PNG;
        }
        if (JPEG.matches(bytes)) {
            return JPEG;
        }
        throw new AppException("INVALID_FILE_FORMAT",
                "Nội dung file không đúng định dạng ảnh JPG hoặc PNG, vui lòng kiểm tra lại", HttpStatus.BAD_REQUEST);
    }

    // Excel: POI tự kiểm khi mở; csv/txt/md: kiểm bảng mã UTF-8 khi đọc
    private boolean matches(byte[] bytes) {
        return switch (this) {
            case DOCX -> bytes.length >= 4 && bytes[0] == 'P' && bytes[1] == 'K' && bytes[2] == 3 && bytes[3] == 4;
            case PDF -> containsPdfMagic(bytes);
            case JPEG -> bytes.length >= 3 && bytes[0] == (byte) 0xFF && bytes[1] == (byte) 0xD8
                    && bytes[2] == (byte) 0xFF;
            case PNG -> startsWith(bytes, PNG_MAGIC);
            default -> true;
        };
    }

    private static boolean startsWith(byte[] bytes, byte[] prefix) {
        if (bytes.length < prefix.length) {
            return false;
        }
        for (int i = 0; i < prefix.length; i++) {
            if (bytes[i] != prefix[i]) {
                return false;
            }
        }
        return true;
    }

    private static boolean containsPdfMagic(byte[] bytes) {
        int last = Math.min(bytes.length, PDF_HEADER_WINDOW) - PDF_MAGIC.length;
        for (int i = 0; i <= last; i++) {
            int j = 0;
            while (j < PDF_MAGIC.length && bytes[i + j] == PDF_MAGIC[j]) {
                j++;
            }
            if (j == PDF_MAGIC.length) {
                return true;
            }
        }
        return false;
    }
}
