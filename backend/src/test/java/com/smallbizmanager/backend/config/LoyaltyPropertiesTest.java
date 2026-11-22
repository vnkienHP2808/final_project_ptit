package com.smallbizmanager.backend.config;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;

import com.smallbizmanager.backend.entity.Customer;
import com.smallbizmanager.backend.entity.Invoice;
import com.smallbizmanager.backend.enums.InvoiceStatus;
import com.smallbizmanager.backend.enums.InvoiceType;

/** Điểm tích lũy của một hóa đơn: chỉ hóa đơn bán đã hoàn tất, có khách, mỗi vnd-per-point đồng được 1 điểm. */
class LoyaltyPropertiesTest {

    LoyaltyProperties loyalty = new LoyaltyProperties();

    Invoice invoice(String total, InvoiceType type, InvoiceStatus status, boolean withCustomer) {
        Invoice invoice = new Invoice();
        invoice.setTotalAmount(new BigDecimal(total));
        invoice.setType(type);
        invoice.setStatus(status);
        if (withCustomer) {
            invoice.setCustomer(new Customer());
        }
        return invoice;
    }

    @Test
    void aCompletedSaleWithACustomerEarnsOnePointPerUnitRoundedDown() {
        assertEquals(12, loyalty.pointsFor(invoice("129999", InvoiceType.SALE, InvoiceStatus.COMPLETED, true)));
    }

    @Test
    void walkInDraftCancelledAndReturnInvoicesEarnNothing() {
        assertEquals(0, loyalty.pointsFor(invoice("129999", InvoiceType.SALE, InvoiceStatus.COMPLETED, false)));
        assertEquals(0, loyalty.pointsFor(invoice("129999", InvoiceType.SALE, InvoiceStatus.DRAFT, true)));
        assertEquals(0, loyalty.pointsFor(invoice("129999", InvoiceType.SALE, InvoiceStatus.CANCELLED, true)));
        assertEquals(0, loyalty.pointsFor(invoice("129999", InvoiceType.RETURN, InvoiceStatus.COMPLETED, true)));
    }

    @Test
    void theRateComesFromConfiguration() {
        loyalty.setVndPerPoint(new BigDecimal("1000"));
        assertEquals(129, loyalty.pointsFor(invoice("129999", InvoiceType.SALE, InvoiceStatus.COMPLETED, true)));
    }
}
