package com.smallbizmanager.backend.controller;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

import java.util.List;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import com.smallbizmanager.backend.dto.request.CreateCustomerRequest;
import com.smallbizmanager.backend.dto.request.UpdateCustomerRequest;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.CustomerGroupPolicyResponse;
import com.smallbizmanager.backend.dto.response.CustomerPosResponse;
import com.smallbizmanager.backend.dto.response.CustomerResponse;
import com.smallbizmanager.backend.dto.response.InvoiceDetail;
import com.smallbizmanager.backend.enums.CustomerGroup;
import com.smallbizmanager.backend.service.CustomerService;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

@RestController
@RequestMapping("/api/customers")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
@Validated
public class CustomerController {

    CustomerService customerService;

    @GetMapping("")
    @PreAuthorize("hasAnyRole('OWNER', 'SALES_STAFF')")
    public ApiResponse<Page<CustomerResponse>> getCustomers(
        @RequestParam(name = "page", required = false, defaultValue = "0") @Min(0) int page,
        @RequestParam(name = "size", required = false, defaultValue = "10") @Min(1) @Max(100) int size,
        @RequestParam(name = "search", required = false) String search,
        @RequestParam(name = "group", required = false) CustomerGroup group
    ){
        Pageable pageable = PageRequest.of(page, size, Sort.by(Sort.Direction.ASC, "id"));

        Page<CustomerResponse> data = customerService.getCustomers(search, group, pageable);
        return ApiResponse.<Page<CustomerResponse>>builder()
                        .code(200)
                        .message("Lấy danh sách khách hàng thành công")
                        .data(data)
                        .build();
    }

    @PostMapping("")
    @PreAuthorize("hasAnyRole('OWNER', 'SALES_STAFF')")
    public ApiResponse<CustomerResponse> createCustomer(@Valid @RequestBody CreateCustomerRequest request){

        CustomerResponse data = customerService.createCustomer(request);
        return ApiResponse.<CustomerResponse>builder()
                        .code(201)
                        .message("Tạo mới khách hàng thành công")
                        .data(data)
                        .build();
    }

    @PutMapping ("/{id}")
    @PreAuthorize("hasAnyRole('OWNER', 'SALES_STAFF')")
    public ApiResponse<CustomerResponse> updateCustomer(
        @Valid @RequestBody UpdateCustomerRequest request,
        @PathVariable(name = "id") Long id
    ){

        CustomerResponse data = customerService.updateCustomer(id, request);
        return ApiResponse.<CustomerResponse>builder()
                        .code(200)
                        .message("Cập nhật khách hàng thành công")
                        .data(data)
                        .build();
    }

    @DeleteMapping("/{id}")
    @PreAuthorize("hasAnyRole('OWNER', 'SALES_STAFF')")
    public ApiResponse<Void> deleteCustomer(@PathVariable(name = "id") Long id){

        customerService.deleteCustomer(id);
        return ApiResponse.<Void>builder()
                        .code(200)
                        .message("Xóa khách hàng thành công")
                        .data(null)
                        .build();
    }

    @GetMapping("/{id}/invoices")
    @PreAuthorize("hasAnyRole('OWNER', 'SALES_STAFF')")
    public ApiResponse<InvoiceDetail> getCustomerInvoices(
            @PathVariable(name = "id") Long id,
            @RequestParam(name = "page", required = false, defaultValue = "0") @Min(0) int page,
            @RequestParam(name = "size", required = false, defaultValue = "10") @Min(1) @Max(100) int size){

        Pageable pageable = PageRequest.of(page, size, Sort.by(Sort.Direction.DESC, "createdAt"));
        InvoiceDetail data = customerService.getCustomerInvoices(id, pageable);

        return ApiResponse.<InvoiceDetail>builder()
                        .code(200)
                        .message("Lấy danh sách đơn hàng của khách hàng thành công")
                        .data(data)
                        .build();
    }

    // api tìm khách khi mua hàng
    @GetMapping("/pos")
    @PreAuthorize("hasAnyRole('OWNER', 'SALES_STAFF')")
    public ApiResponse<CustomerPosResponse> getCustomerPos(
        @RequestParam(name = "phone", required = true) String phone
    ){

        return ApiResponse.<CustomerPosResponse>builder()
                        .code(200)
                        .message("Lấy thông tin khách mua hàng thành công")
                        .data(customerService.getCustomerPos(phone))
                        .build();
    }

    @GetMapping("/group-policies")
    @PreAuthorize("hasAnyRole('OWNER', 'SALES_STAFF')")
    public ApiResponse<List<CustomerGroupPolicyResponse>> getGroupPolicies(){
        List<CustomerGroupPolicyResponse> data = customerService.getGroupPolicies();
        return ApiResponse.<List<CustomerGroupPolicyResponse>>builder()
                        .code(200)
                        .message("Lấy danh sách chính sách nhóm khách hàng thành công")
                        .data(data)
                        .build();
    }
}
