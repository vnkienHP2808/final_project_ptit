package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.request.CreateCustomerRequest;
import com.smallbizmanager.backend.dto.request.UpdateCustomerRequest;
import com.smallbizmanager.backend.dto.response.CustomerPosResponse;
import com.smallbizmanager.backend.dto.response.CustomerResponse;
import com.smallbizmanager.backend.dto.response.InvoiceDetail;
import com.smallbizmanager.backend.entity.Customer;
import com.smallbizmanager.backend.entity.CustomerGroupPolicy;
import com.smallbizmanager.backend.entity.Invoice;
import com.smallbizmanager.backend.enums.CustomerGroup;
import com.smallbizmanager.backend.enums.InvoiceStatus;
import com.smallbizmanager.backend.enums.PaymentStatus;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.CustomerGroupPolicyRepository;
import com.smallbizmanager.backend.repository.CustomerRepository;
import com.smallbizmanager.backend.repository.InvoiceRepository;
import com.smallbizmanager.backend.util.CodeGenerator;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import lombok.extern.slf4j.Slf4j;

@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
@Slf4j
public class CustomerService {

    CustomerRepository customerRepository;
    CodeGenerator codeGenerator;
    InvoiceRepository invoiceRepository;
    CustomerGroupPolicyRepository customerGroupPolicyRepository;

    // danh sách khách hàng: tìm theo tên/mã/sđt/email, lọc theo nhóm.
    @Transactional(readOnly = true)
    public Page<CustomerResponse> getCustomers(String search, CustomerGroup group, Pageable pageable) {
        String keyword = (search == null || search.isBlank())
                ? null
                : "%" + search.trim().toLowerCase() + "%";

        Page<Customer> page = customerRepository.searchCustomers(keyword, group, pageable);

        List<Long> ids = page.map(Customer::getId).toList();
        Map<Long, BigDecimal> debtsByCustomer = ids.isEmpty()
                ? Map.of()
                : customerRepository.findDebtsByCustomerIds(ids, PaymentStatus.PAID, InvoiceStatus.COMPLETED).stream()
                        .collect(Collectors.toMap(
                                row -> ((Number) row[0]).longValue(),
                                row -> (BigDecimal) row[1]));

        return page.map(customer -> toResponse(
                customer,
                debtsByCustomer.getOrDefault(customer.getId(), BigDecimal.ZERO)));
    }

    @Transactional
    public CustomerResponse createCustomer(CreateCustomerRequest request){
        if (request.phone() != null && !request.phone().isBlank()
                && customerRepository.existsByPhoneAndIsDeletedFalse(request.phone())) {
            throw new AppException("PHONE_ALREADY_EXISTS", "Số điện thoại đã được đăng ký cho khách hàng khác", HttpStatus.CONFLICT);
        }

        CustomerGroup group = request.customerGroup() != null
                ? request.customerGroup()
                : CustomerGroup.RETAIL;

        Customer customer = new Customer();
        customer.setCode(nextCustomerCode());
        customer.setName(request.name().trim());
        customer.setPhone(request.phone());
        customer.setEmail(request.email());
        customer.setAddress(request.address());
        customer.setCustomerGroup(group);
        customer.setCreditLimit(group == CustomerGroup.WHOLESALE ? request.creditLimit() : null);
        customer.setNote(request.note());
        customer.setPoint(0);

        Customer savedCustomer;
        try {
            savedCustomer = customerRepository.save(customer);
        } catch (DataIntegrityViolationException ex) {
            throw new AppException("CUSTOMER_ALREADY_EXISTS", "Mã hoặc số điện thoại khách hàng đã tồn tại", HttpStatus.CONFLICT);
        }

        return toResponse(savedCustomer, BigDecimal.ZERO);
    }

    private String nextCustomerCode() {
        return codeGenerator.nextCode("customer:seq", "KH-",
                customerRepository::findMaxCodeNumber, customerRepository::existsByCode);
    }

    @Transactional
    public CustomerResponse updateCustomer(Long id, UpdateCustomerRequest request) {
        Customer customer = customerRepository.findById(id)
                .orElseThrow(() -> new AppException("CUSTOMER_NOT_FOUND", "Không tìm thấy khách hàng", HttpStatus.NOT_FOUND));
        
        if (Boolean.TRUE.equals(customer.getIsDeleted())) {
            throw new AppException("CUSTOMER_DELETED", "Khách hàng đã bị xóa", HttpStatus.NOT_FOUND);
        }

        if (request.name() != null && !request.name().isBlank()) {
            customer.setName(request.name().trim());
        }
        if (request.phone() != null && !request.phone().isBlank()
                && !request.phone().equals(customer.getPhone())
                && customerRepository.existsByPhoneAndIdNot(request.phone(), customer.getId())
                && customerRepository.existsByPhoneAndIsDeletedFalse(request.phone())) {
            throw new AppException("PHONE_ALREADY_EXISTS", "Số điện thoại đã được đăng ký cho khách hàng khác", HttpStatus.CONFLICT);
        }
        if (request.phone() != null) {
            customer.setPhone(request.phone().isBlank() ? null : request.phone());
        }
        if (request.email() != null) {
            customer.setEmail(request.email().isBlank() ? null : request.email());
        }
        if (request.address() != null) {
            customer.setAddress(request.address().isBlank() ? null : request.address());
        }
        if (request.customerGroup() != null) {
            customer.setCustomerGroup(request.customerGroup());
        }

        if (customer.getCustomerGroup() != CustomerGroup.WHOLESALE) {
            customer.setCreditLimit(null);
        } else if (request.creditLimit() != null) {
            customer.setCreditLimit(request.creditLimit());
        }
        if (request.note() != null) {
            customer.setNote(request.note().isBlank() ? null : request.note());
        }

        Customer savedCustomer = customerRepository.save(customer);
        BigDecimal debt = customerRepository.findDebtsByCustomerIds(List.of(savedCustomer.getId()), PaymentStatus.PAID, InvoiceStatus.COMPLETED)
                .stream()
                .findFirst()
                .map(row -> (BigDecimal) row[1])
                .orElse(BigDecimal.ZERO);
        return toResponse(savedCustomer, debt);
    }

    @Transactional
    public void deleteCustomer(Long id) {
        Customer customer = customerRepository.findById(id)
                .orElseThrow(() -> new AppException("CUSTOMER_NOT_FOUND", "Không tìm thấy khách hàng", HttpStatus.NOT_FOUND));
        
        if (Boolean.TRUE.equals(customer.getIsDeleted())) {
            return;
        }
        if (invoiceRepository.countByCustomer_IdAndPaymentStatusNotAndStatus(id, PaymentStatus.PAID, InvoiceStatus.COMPLETED) > 0) {
            throw new AppException("CUSTOMER_HAS_DEBT", "Khách hàng đang có công nợ, yêu cầu xử lý công nợ trước", HttpStatus.CONFLICT);
        }

        customer.setIsDeleted(true);
        customerRepository.save(customer);
    }

    private CustomerResponse toResponse(Customer customer, BigDecimal debt) {
        return new CustomerResponse(
                customer.getId(),
                customer.getCode(),
                customer.getName(),
                customer.getPhone(),
                customer.getEmail(),
                customer.getAddress(),
                customer.getCustomerGroup(),
                customer.getCreditLimit(),
                customer.getPoint(),
                debt);
    }

    @Transactional(readOnly = true)
    public InvoiceDetail getCustomerInvoices(Long customerId, Pageable pageable){
        Customer customer = customerRepository.findById(customerId)
                    .orElseThrow(() -> new AppException("CUSTOMER_NOT_FOUND", "Khách hàng không tồn tại", HttpStatus.NOT_FOUND));
        if (Boolean.TRUE.equals(customer.getIsDeleted())) {
            throw new AppException("CUSTOMER_NOT_FOUND", "Khách hàng không tồn tại", HttpStatus.NOT_FOUND);
        }

        BigDecimal debt = customerRepository.findDebtsByCustomerIds(List.of(customerId), PaymentStatus.PAID, InvoiceStatus.COMPLETED).stream()
                                            .findFirst()
                                            .map(row -> (BigDecimal) row[1])
                                            .orElse(BigDecimal.ZERO);

        Page<Invoice> invoicePage = invoiceRepository.findByCustomer_Id(customerId, pageable);
        List<Long> ids = invoicePage.map(Invoice::getId).toList();

        Map<Long, Long> countItems = ids.isEmpty()
                ? Map.of()
                : invoiceRepository.findCountItemsByInvoiceIds(ids).stream()
                                .collect(Collectors.toMap(
                                    row -> ((Number) row[0]).longValue(),
                                    row -> ((Number) row[1]).longValue())
                                );

        List<InvoiceDetail.InvoiceSummary> summaries = invoicePage.stream()
                .map(inv -> new InvoiceDetail.InvoiceSummary(
                        inv.getId(),
                        inv.getCode(),
                        inv.getCreatedAt(),
                        inv.getType(),
                        inv.getPaymentMethod(),
                        inv.getSubtotal(),
                        inv.getDiscountAmount(),
                        inv.getTaxAmount(),
                        inv.getTotalAmount(),
                        inv.getPaidAmount(),
                        inv.getTotalAmount().subtract(inv.getPaidAmount()),
                        inv.getPaymentStatus(),
                        inv.getStatus(),
                        countItems.getOrDefault(inv.getId(), 0L)))
                .toList();

        return new InvoiceDetail(
            customerId,
            customer.getName(),
            customer.getPhone(),
            customer.getEmail(),
            debt,
            invoicePage.getTotalElements(),
            invoicePage.getTotalPages(),
            summaries
        );
    }

    @Transactional(readOnly = true)
    public CustomerPosResponse getCustomerPos(String keysearch){
        String keyword = (keysearch == null || keysearch.isBlank())
                ? null
                : "%" + keysearch.trim().toLowerCase() + "%";
        
        Customer customer = customerRepository.findByKeyword(keyword)
                .orElseThrow(() -> new AppException("CUSTOMER_NOT_FOUND", "Khách hàng không tồn tại", HttpStatus.NOT_FOUND));

        CustomerGroupPolicy customerGroupPolicy = customerGroupPolicyRepository.findByCustomerGroup(customer.getCustomerGroup())
                        .orElse(null);
        

        return new CustomerPosResponse(
            customer.getId(),
            customer.getCode(),
            customer.getName(),
            customer.getPhone(),
            customer.getCustomerGroup(),
            customer.getPoint(),
            customerGroupPolicy == null ? null : customerGroupPolicy.getDefaultDiscountRate(),
            customerGroupPolicy == null ? null : customerGroupPolicy.getMaxDiscountRate()
        );
    }
}
