package com.smallbizmanager.backend.scheduler;

import java.time.Duration;
import java.time.Instant;

import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.enums.InvoiceStatus;
import com.smallbizmanager.backend.enums.PaymentMethod;
import com.smallbizmanager.backend.repository.InvoiceRepository;
import com.smallbizmanager.backend.service.InvoiceService;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import lombok.extern.slf4j.Slf4j;

@Component 
@Slf4j 
@RequiredArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
public class InvoiceCleanupSchedule {
InvoiceRepository invoiceRepository;

    @Scheduled(fixedDelay = 5 * 60 * 1000)
    @Transactional
    public void cancelExpiredTransferDrafts() {
        Instant cutoff = Instant.now().minus(Duration.ofMinutes(InvoiceService.TRANSFER_DRAFT_CANCEL_AFTER_MINUTES));

        int cancelled = invoiceRepository.cancelExpiredDrafts(InvoiceStatus.CANCELLED, InvoiceStatus.DRAFT, PaymentMethod.TRANSFER, cutoff);

        if (cancelled > 0) {
            log.info("Đã hủy {} đơn chuyển khoản quá hạn", cancelled);
        }
    }
}