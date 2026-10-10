package com.smallbizmanager.backend.service;

import org.springframework.stereotype.Service;

import com.smallbizmanager.backend.repository.InvoiceRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import lombok.extern.slf4j.Slf4j;

@Service 
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor 
@Slf4j 
public class InvoiceService {
    
    InvoiceRepository invoiceRepository;
}
