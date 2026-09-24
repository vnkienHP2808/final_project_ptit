package com.smallbizmanager.backend.service.email;

import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

import com.smallbizmanager.backend.dto.SendMailEvent;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import lombok.extern.slf4j.Slf4j;

@Component
@RequiredArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@Slf4j
public class SendMailListener {

    EmailService emailService;

    @Async
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void handle(SendMailEvent event) {
        try {
            emailService.send(event.to(), event.subject(), event.content());
        } catch (Exception ex) {
            log.error("Gửi mail cho {} thất bại: {}", event.to(), ex.getMessage());
        }
    }
}
