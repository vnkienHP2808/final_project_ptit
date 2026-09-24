package com.smallbizmanager.backend.repository;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;

import com.smallbizmanager.backend.entity.UserRole;

public interface UserRoleRepository extends JpaRepository<UserRole, Long> {

    @Modifying(flushAutomatically=true)
    void deleteAllByUser_Id(Long userId);
}
