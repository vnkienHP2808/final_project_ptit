package com.smallbizmanager.backend.config;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.stereotype.Component;
import org.springframework.validation.annotation.Validated;

import com.smallbizmanager.backend.enums.Region;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import lombok.Getter;
import lombok.Setter;

// Tham số tính lương mặc định nằm trong application.yaml (payroll.*), không hardcode
// trong service. Bảng salary_rules có thể ghi đè từng key theo thời gian; key không có
// dòng hiệu lực mới dùng giá trị mặc định ở đây. Khi luật thay đổi có thể sửa cấu hình
// hoặc thêm quy tắc mới mà không cần deploy lại code.
@Getter
@Setter
@Component
@Validated
@ConfigurationProperties(prefix = "payroll")
public class PayrollProperties {

    @NotNull
    private Region region = Region.I;

    // vùng -> mức lương tối thiểu tháng (VND)
    @NotEmpty
    private Map<String, BigDecimal> minimumWages = new LinkedHashMap<>();

    @Valid
    @NotNull
    private Insurance insurance = new Insurance();

    @Valid
    @NotNull
    private Tax tax = new Tax();

    @Valid
    @NotNull
    private Overtime overtime = new Overtime();

    @Valid
    @NotNull
    private Work work = new Work();

    public BigDecimal minimumWage() {
        return minimumWage(region);
    }

    public BigDecimal minimumWage(Region region) {
        BigDecimal value = minimumWages.get(region.name());
        if (value == null) {
            throw new IllegalStateException(
                    "Thiếu cấu hình payroll.minimum-wages." + region.name());
        }
        return value;
    }

    @Getter
    @Setter
    public static class Insurance {

        // NLĐ đóng BHXH 8% + BHYT 1,5%
        @NotNull
        private BigDecimal bhxhBhytRate;

        // NLĐ đóng BHTN 1%
        @NotNull
        private BigDecimal bhtnRate;

        @NotNull
        private BigDecimal floor;

        @NotNull
        private BigDecimal bhxhBhytCap;

        // trần BHTN = số lần lương tối thiểu vùng
        @NotNull
        private BigDecimal bhtnCapMultiplier;

        // nghỉ không lương từ số ngày này trở lên thì không đóng BH trong tháng
        @NotNull
        private Integer unpaidDaysNoInsurance;
    }

    @Getter
    @Setter
    public static class Tax {

        @NotNull
        private BigDecimal selfDeduction;

        @NotNull
        private BigDecimal dependentDeduction;

        @NotNull
        private BigDecimal probationThreshold;

        @NotNull
        private BigDecimal probationRate;

        // khấu trừ khác tối đa theo tỷ lệ phần còn lại sau BH + thuế
        @NotNull
        private BigDecimal maxOtherDeductionRate;

        @Valid
        @NotEmpty
        private List<TaxBracket> brackets = new ArrayList<>();
    }

    @Getter
    @Setter
    public static class TaxBracket {

        // null = bậc cuối, không giới hạn
        private Long upTo;

        // thuế suất dạng thập phân: 0.05 = 5%
        @NotNull
        private BigDecimal rate;
    }

    @Getter
    @Setter
    public static class Overtime {

        @NotNull
        private BigDecimal normalRate;

        @NotNull
        private BigDecimal weeklyRestRate;

        @NotNull
        private BigDecimal holidayRate;
    }

    @Getter
    @Setter
    public static class Work {

        // số giờ của một ngày công, dùng quy đổi lương tháng -> lương giờ
        @NotNull
        private BigDecimal hoursPerDay;
    }
}
