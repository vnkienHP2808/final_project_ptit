package com.smallbizmanager.backend.entity;

import java.time.Instant;

import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UpdateTimestamp;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

@Entity
@Table(name = "customers")
@Getter
@Setter
@NoArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;

    @Column(name = "code", length = 20, nullable = false, unique = true)
    @NotBlank(message = "Mã khách hàng không được để trống")
    String code;

    @Column(name = "name", length = 255, nullable = false)
    @NotBlank(message = "Tên khách hàng không được để trống")
    String name;

    @Column(name = "phone", length = 20, unique = true)
    String phone;

    @Column(name = "email", length = 100)
    String email;


    @Column(name = "address", length = 500)
    String address;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_group_policy_id", nullable = false)
    @NotNull(message = "Chính sách nhóm khách hàng không được để trống")
    CustomerGroupPolicy customerGroupPolicy;

    @Column(name = "point", nullable = false)
    @NotNull
    Integer point = 0;

    @Column(name = "note", length = 500)
    String note;

    @Column(name = "is_deleted", nullable = false)
    @NotNull
    Boolean isDeleted = false;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false)
    Instant createdAt;

    @UpdateTimestamp
    @Column(name = "updated_at", nullable = false)
    Instant updatedAt;
}
