package com.smallbizmanager.backend.repository;

import org.springframework.data.jpa.repository.JpaRepository;

import com.smallbizmanager.backend.entity.CustomerGroupPolicy;
import com.smallbizmanager.backend.enums.CustomerGroup;

public interface CustomerGroupPolicyRepository extends JpaRepository<CustomerGroupPolicy, Long> {
    CustomerGroupPolicy findByCustomerGroup(CustomerGroup customerGroup);
}