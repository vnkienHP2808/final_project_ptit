package com.smallbizmanager.backend.service;

import java.math.BigDecimal;

import org.springframework.beans.factory.annotation.Value;

import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.multipart.MultipartFile;

import com.smallbizmanager.backend.dto.request.CreateEmployeeRequest;
import com.smallbizmanager.backend.dto.request.UpdateEmployeeRequest;
import com.smallbizmanager.backend.dto.response.EmployeeResponse;
import com.smallbizmanager.backend.entity.Attachment;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.enums.ContractType;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.EmployeeRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import lombok.experimental.NonFinal;
import lombok.extern.slf4j.Slf4j;

@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
@Slf4j
public class EmployeeService {

    EmployeeRepository employeeRepository;
    StringRedisTemplate stringRedisTemplate;
    AttachmentService attachmentService;

    @Value("${payroll.minimum-wage:4960000}")
    @NonFinal 
    BigDecimal minimumWage;

    private static final String EMPLOYEE_SEQ_KEY = "employee:seq";
    private static final int MAX_CODE_ATTEMPTS = 50;
    private static final int SYNC_AFTER_COLLISIONS = 10;

    @Transactional(readOnly = true)
    public Page<EmployeeResponse> getEmployees(String search, String department,
            ContractType contractType, Boolean workingOnly, Pageable pageable) {
        String keyword = (search == null || search.isBlank())
                ? null
                : "%" + search.trim().toLowerCase() + "%";
        String dept = (department == null || department.isBlank()) ? null : department.trim();

        Page<Employee> page = employeeRepository.searchEmployees(keyword, dept, contractType, workingOnly, pageable);

        return page.map(employee -> new EmployeeResponse(
                employee.getId(),
                employee.getCode(),
                employee.getFullName(),
                employee.getDob(),
                employee.getGender(),
                employee.getIdNumber(),
                employee.getAddress(),
                employee.getPhone(),
                employee.getEmail(),
                employee.getDepartment(),
                employee.getPosition(),
                employee.getContractType(),
                employee.getStartDate(),
                employee.getEndDate(),
                employee.getBaseSalary(),
                employee.getInsuranceNo(),
                employee.getPersonalTaxCode(),
                employee.getBankAccount(),
                null));
    }

    public EmployeeResponse createEmployee(CreateEmployeeRequest request, MultipartFile contractFile, Long uploaderId) {
        if (request.idNumber() != null && !request.idNumber().isBlank()
                && employeeRepository.existsByIdNumberAndIsDeletedFalse(request.idNumber())) {
            throw new AppException("ID_NUMBER_ALREADY_EXISTS", "Số CMND/CCCD đã được đăng ký cho nhân viên khác", HttpStatus.CONFLICT);
        }
        if (request.baseSalary().compareTo(minimumWage) < 0) {
            throw new AppException("SALARY_BELOW_MINIMUM", "Lương cơ bản thấp hơn mức tối thiểu", HttpStatus.BAD_REQUEST);
        }

        Employee employee = new Employee();
        employee.setCode(nextEmployeeCode());
        employee.setFullName(request.fullName().trim());
        employee.setDob(request.dob());
        employee.setGender(request.gender());
        employee.setIdNumber(request.idNumber());
        employee.setAddress(request.address());
        employee.setPhone(request.phone());
        employee.setEmail(request.email());
        employee.setDepartment(request.department());
        employee.setPosition(request.position());
        employee.setStartDate(request.startDate());
        employee.setContractType(request.contractType());
        employee.setBaseSalary(request.baseSalary());
        employee.setInsuranceNo(request.insuranceNo());
        employee.setInsuranceJoinDate(request.insuranceJoinDate());
        employee.setPersonalTaxCode(request.personalTaxCode());
        employee.setBankAccount(request.bankAccount());

        Employee savedEmployee;
        try {
            savedEmployee = employeeRepository.save(employee);
        } catch (DataIntegrityViolationException ex) {
            throw new AppException("EMPLOYEE_ALREADY_EXISTS", "Mã hoặc số CMND/CCCD nhân viên đã tồn tại", HttpStatus.CONFLICT);
        }

        Attachment contract = null;
        if (contractFile != null && !contractFile.isEmpty()) {
            try {
                contract = attachmentService.upload(contractFile, "EMPLOYEE", savedEmployee.getId(), uploaderId);
            } catch (Exception ex) {
                // hồ sơ đã tạo xong, upload lỗi thì bổ sung sau bằng API thay hợp đồng
                log.error("Upload hợp đồng cho nhân viên {} thất bại: {}", savedEmployee.getCode(), ex.getMessage());
            }
        }

        return new EmployeeResponse(
                savedEmployee.getId(),
                savedEmployee.getCode(),
                savedEmployee.getFullName(),
                savedEmployee.getDob(),
                savedEmployee.getGender(),
                savedEmployee.getIdNumber(),
                savedEmployee.getAddress(),
                savedEmployee.getPhone(),
                savedEmployee.getEmail(),
                savedEmployee.getDepartment(),
                savedEmployee.getPosition(),
                savedEmployee.getContractType(),
                savedEmployee.getStartDate(),
                savedEmployee.getEndDate(),
                savedEmployee.getBaseSalary(),
                savedEmployee.getInsuranceNo(),
                savedEmployee.getPersonalTaxCode(),
                savedEmployee.getBankAccount(),
                contractUrl(contract != null ? contract.getFileKey() : null));
    }

    private String contractUrl(String fileKey) {
        if (fileKey == null) {
            return null;
        }
        try {
            return attachmentService.presignedUrl(fileKey);
        } catch (Exception ex) {
            log.error("Không tạo được contractUrl cho fileKey={}: {}", fileKey, ex.getMessage());
            return null;
        }
    }

    public EmployeeResponse replaceContract(Long id, MultipartFile file, Long uploaderId) {
        Employee employee = employeeRepository.findById(id)
                .orElseThrow(() -> new AppException("EMPLOYEE_NOT_FOUND", "Không tìm thấy nhân viên", HttpStatus.NOT_FOUND));

        if (Boolean.TRUE.equals(employee.getIsDeleted())) {
            throw new AppException("EMPLOYEE_NOT_FOUND", "Không tìm thấy nhân viên", HttpStatus.NOT_FOUND);
        }

        Attachment fresh = attachmentService.upload(file, "EMPLOYEE", id, uploaderId);
        attachmentService.demoteOthers("EMPLOYEE", id, fresh.getId());

        return new EmployeeResponse(
                employee.getId(),
                employee.getCode(),
                employee.getFullName(),
                employee.getDob(),
                employee.getGender(),
                employee.getIdNumber(),
                employee.getAddress(),
                employee.getPhone(),
                employee.getEmail(),
                employee.getDepartment(),
                employee.getPosition(),
                employee.getContractType(),
                employee.getStartDate(),
                employee.getEndDate(),
                employee.getBaseSalary(),
                employee.getInsuranceNo(),
                employee.getPersonalTaxCode(),
                employee.getBankAccount(),
                contractUrl(fresh.getFileKey()));
    }


    private String nextEmployeeCode() {
        boolean synced = false;
        for (int attempt = 0; attempt < MAX_CODE_ATTEMPTS; attempt++) {
            Long seq = stringRedisTemplate.opsForValue().increment(EMPLOYEE_SEQ_KEY);
            String code = "NV-" + String.format("%05d", seq);
            if (!employeeRepository.existsByCode(code)) {
                return code;
            }
            if (!synced && attempt + 1 >= SYNC_AFTER_COLLISIONS) {
                syncSequenceFromDb();
                synced = true;
            }
        }
        throw new AppException("CODE_GENERATION_FAILED", "Không sinh được mã nhân viên, vui lòng thử lại", HttpStatus.INTERNAL_SERVER_ERROR);
    }

    private void syncSequenceFromDb() {
        try {
            Integer max = employeeRepository.findMaxCodeNumber();
            if (max == null) {
                return;
            }
            long current = 0;
            try {
                String raw = stringRedisTemplate.opsForValue().get(EMPLOYEE_SEQ_KEY);
                current = raw == null ? 0 : Long.parseLong(raw);
            } catch (NumberFormatException ignored) {
            }
            if (max > current) {
                stringRedisTemplate.opsForValue().set(EMPLOYEE_SEQ_KEY, String.valueOf(max));
            }
        } catch (Exception ex) {
            log.warn("Không đồng bộ được sequence mã nhân viên: {}", ex.getMessage());
        }
    }

    @Transactional
    public void deleteEmployee(Long id) {
        Employee employee = employeeRepository.findById(id)
                .orElseThrow(() -> new AppException("EMPLOYEE_NOT_FOUND", "Không tìm thấy nhân viên", HttpStatus.NOT_FOUND));
        if (Boolean.TRUE.equals(employee.getIsDeleted())) {
            return;
        }

        employee.setIsDeleted(true);
        employeeRepository.save(employee);
    }

    @Transactional
    public EmployeeResponse updateEmployee(Long id, UpdateEmployeeRequest request) {
        Employee employee = employeeRepository.findById(id)
                .orElseThrow(() -> new AppException("EMPLOYEE_NOT_FOUND", "Không tìm thấy nhân viên", HttpStatus.NOT_FOUND));
        if (Boolean.TRUE.equals(employee.getIsDeleted())) {
            throw new AppException("EMPLOYEE_NOT_FOUND", "Không tìm thấy nhân viên", HttpStatus.NOT_FOUND);
        }

        if (request.fullName() != null && !request.fullName().isBlank()) {
            employee.setFullName(request.fullName().trim());
        }
        if (request.dob() != null) {
            employee.setDob(request.dob());
        }
        if (request.gender() != null) {
            employee.setGender(request.gender());
        }
        if (request.idNumber() != null && !request.idNumber().isBlank()
                && !request.idNumber().equals(employee.getIdNumber())
                && employeeRepository.existsByIdNumberAndIsDeletedFalse(request.idNumber())) {
            throw new AppException("ID_NUMBER_ALREADY_EXISTS", "Số CMND/CCCD đã được đăng ký cho nhân viên khác", HttpStatus.CONFLICT);
        }
        if (request.idNumber() != null) {
            employee.setIdNumber(request.idNumber().isBlank() ? null : request.idNumber());
        }
        if (request.address() != null) {
            employee.setAddress(request.address().isBlank() ? null : request.address());
        }
        if (request.phone() != null) {
            employee.setPhone(request.phone().isBlank() ? null : request.phone());
        }
        if (request.email() != null) {
            employee.setEmail(request.email().isBlank() ? null : request.email());
        }
        if (request.department() != null) {
            employee.setDepartment(request.department().isBlank() ? null : request.department());
        }
        if (request.position() != null) {
            employee.setPosition(request.position().isBlank() ? null : request.position());
        }
        if (request.startDate() != null) {
            employee.setStartDate(request.startDate());
        }
        if (request.endDate() != null) {
            employee.setEndDate(request.endDate());
        }

        if (employee.getEndDate() != null && employee.getEndDate().isBefore(employee.getStartDate())) {
            throw new AppException("INVALID_EMPLOYMENT_DATES", "Ngày nghỉ việc phải sau hoặc bằng ngày vào làm", HttpStatus.BAD_REQUEST);
        }
        
        if (request.contractType() != null) {
            employee.setContractType(request.contractType());
        }
        if (request.baseSalary() != null) {
            if (request.baseSalary().compareTo(minimumWage) < 0) {
                throw new AppException("SALARY_BELOW_MINIMUM", "Lương cơ bản thấp hơn mức tối thiểu vùng", HttpStatus.BAD_REQUEST);
            }
            employee.setBaseSalary(request.baseSalary());
        }
        if (request.insuranceNo() != null) {
            employee.setInsuranceNo(request.insuranceNo().isBlank() ? null : request.insuranceNo());
        }
        if (request.insuranceJoinDate() != null) {
            employee.setInsuranceJoinDate(request.insuranceJoinDate());
        }
        if (request.personalTaxCode() != null) {
            employee.setPersonalTaxCode(request.personalTaxCode().isBlank() ? null : request.personalTaxCode());
        }
        if (request.bankAccount() != null) {
            employee.setBankAccount(request.bankAccount().isBlank() ? null : request.bankAccount());
        }

        Employee savedEmployee = employeeRepository.save(employee);
        return new EmployeeResponse(
                savedEmployee.getId(),
                savedEmployee.getCode(),
                savedEmployee.getFullName(),
                savedEmployee.getDob(),
                savedEmployee.getGender(),
                savedEmployee.getIdNumber(),
                savedEmployee.getAddress(),
                savedEmployee.getPhone(),
                savedEmployee.getEmail(),
                savedEmployee.getDepartment(),
                savedEmployee.getPosition(),
                savedEmployee.getContractType(),
                savedEmployee.getStartDate(),
                savedEmployee.getEndDate(),
                savedEmployee.getBaseSalary(),
                savedEmployee.getInsuranceNo(),
                savedEmployee.getPersonalTaxCode(),
                savedEmployee.getBankAccount(),
                contractUrl(attachmentService.primaryFileKey("EMPLOYEE", savedEmployee.getId())));
    }
}
