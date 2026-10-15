package com.smallbizmanager.backend.repository;

import java.util.List;
import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;

import com.smallbizmanager.backend.entity.SalaryTemplate;

public interface SalaryTemplateRepository extends JpaRepository<SalaryTemplate, Long> {

    Optional<SalaryTemplate> findByName(String name);

    List<SalaryTemplate> findAllByOrderByNameAsc();
}
