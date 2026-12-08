package com.smallbizmanager.backend.service.productimport;

import java.text.Normalizer;
import java.util.Locale;
import java.util.regex.Pattern;

// So chữ khi nhập sản phẩm từ file
public final class ProductImportText {

    private static final Pattern MARKS = Pattern.compile("\\p{M}+");
    private static final Pattern PARENS = Pattern.compile("\\([^)]*\\)");
    private static final Pattern NON_ALNUM = Pattern.compile("[^a-z0-9]+");
    private static final Pattern SPACES = Pattern.compile("\\s+");

    private ProductImportText() {
    }

    // khóa so tên cột: bỏ phần trong ngoặc, dấu *, dấu tiếng Việt, chữ hoa ("Đơn vị tính *" -> "don vi tinh")
    public static String key(String text) {
        if (text == null) {
            return "";
        }
        String s = PARENS.matcher(text).replaceAll(" ");
        s = MARKS.matcher(Normalizer.normalize(s, Normalizer.Form.NFD)).replaceAll("");
        s = s.replace('đ', 'd').replace('Đ', 'D').toLowerCase(Locale.ROOT);
        return NON_ALNUM.matcher(s).replaceAll(" ").trim();
    }

    // khóa so tên sản phẩm, nhóm hàng, mức thuế: giữ dấu ("Cà" khác "Ca"), bỏ hoa thường và khoảng trắng thừa
    public static String nameKey(String text) {
        if (text == null) {
            return "";
        }
        String s = Normalizer.normalize(text, Normalizer.Form.NFC).trim();
        return SPACES.matcher(s).replaceAll(" ").toLowerCase(Locale.ROOT);
    }
}
