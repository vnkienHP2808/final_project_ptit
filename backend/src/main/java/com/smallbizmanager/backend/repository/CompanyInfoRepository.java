package com.smallbizmanager.backend.repository;

import org.springframework.data.jpa.repository.JpaRepository;

import com.smallbizmanager.backend.entity.CompanyInfo;

public interface CompanyInfoRepository extends JpaRepository<CompanyInfo, Long> {
}
