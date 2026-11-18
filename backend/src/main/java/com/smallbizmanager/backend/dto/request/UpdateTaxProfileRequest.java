package com.smallbizmanager.backend.dto.request;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

/**
 * Hồ sơ thuế của công ty, lưu riêng như tài khoản ngân hàng: Trợ lý AI dùng chung cho mọi tài khoản. Tách khỏi
 * thông tin chung để lưu được kể cả khi các trường khác (điện thoại cũ...) chưa hợp lệ.
 */
public record UpdateTaxProfileRequest(
    // UNKNOWN | COMPANY | SOLE_PROPRIETOR | HOUSEHOLD (REPORT_ERD.md 4.1)
    @NotBlank(message = "Vui lòng chọn loại hình doanh nghiệp")
    @Pattern(regexp = "^(UNKNOWN|COMPANY|SOLE_PROPRIETOR|HOUSEHOLD)$", message = "Loại hình doanh nghiệp không hợp lệ")
    String businessType,

    @NotBlank(message = "Vui lòng chọn phương pháp tính thuế GTGT")
    @Pattern(regexp = "^(UNKNOWN|DEDUCTION|DIRECT)$", message = "Phương pháp tính thuế GTGT không hợp lệ")
    String vatMethod,

    @Size(max = 255, message = "Ngành nghề chính tối đa 255 ký tự")
    String mainIndustry
) {
}
