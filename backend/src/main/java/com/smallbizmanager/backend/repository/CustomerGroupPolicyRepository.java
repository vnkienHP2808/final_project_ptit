package com.smallbizmanager.backend.repository;

import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;

import com.smallbizmanager.backend.entity.CustomerGroupPolicy;
import com.smallbizmanager.backend.enums.CustomerGroup;

public interface CustomerGroupPolicyRepository extends JpaRepository<CustomerGroupPolicy, Long> {
    Optional<CustomerGroupPolicy> findByCustomerGroup(CustomerGroup customerGroup);
}