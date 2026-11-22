package com.smallbizmanager.backend.config;

import java.math.BigDecimal;
import java.math.RoundingMode;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.stereotype.Component;

import com.smallbizmanager.backend.entity.Invoice;
import com.smallbizmanager.backend.enums.InvoiceStatus;
import com.smallbizmanager.backend.enums.InvoiceType;

import lombok.Getter;
import lombok.Setter;

/** Tích điểm khách hàng: mỗi {@code vndPerPoint} đồng trên hóa đơn bán đã hoàn tất được 1 điểm (làm tròn xuống). */
@Getter
@Setter
@Component
@ConfigurationProperties(prefix = "loyalty")
public class LoyaltyProperties {

    private BigDecimal vndPerPoint = new BigDecimal("10000");

    // điểm hóa đơn này mang lại cho khách; khách lẻ, đơn nháp/hủy, đơn trả hàng = 0
    public int pointsFor(Invoice invoice) {
        if (invoice.getCustomer() == null
                || invoice.getType() != InvoiceType.SALE
                || invoice.getStatus() != InvoiceStatus.COMPLETED) {
            return 0;
        }
        return invoice.getTotalAmount().divide(vndPerPoint, 0, RoundingMode.DOWN).intValue();
    }
}
