package com.smallbizmanager.backend.service;

import java.util.List;

import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.core.userdetails.UsernameNotFoundException;
import org.springframework.stereotype.Service;

import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.entity.User;
import com.smallbizmanager.backend.enums.UserStatus;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.UserRepository;
import com.smallbizmanager.backend.security.CustomUserDetails;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

@Service
@RequiredArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
public class CustomUserDetailsService implements UserDetailsService {

    UserRepository userRepository;
    EmployeeRepository employeeRepository;

    @Override
    public UserDetails loadUserByUsername(String username) throws UsernameNotFoundException {
        User user = userRepository.findByUsername(username)
                .orElseThrow(() -> new UsernameNotFoundException("Không tìm thấy tài khoản: " + username));

        boolean accountNonLocked = user.getStatus() != UserStatus.LOCKED;
        boolean enabled = user.getStatus() == UserStatus.ACTIVE;

        List<SimpleGrantedAuthority> authorities = userRepository.findRoleCodesByUsername(username)
                .stream()
                .map(code -> new SimpleGrantedAuthority("ROLE_" + code))
                .toList();

        Long employeeId = employeeRepository.findByUserId(user.getId())
                .map(Employee::getId)
                .orElse(null);

        return new CustomUserDetails(
                user.getId(),
                user.getUsername(),
                user.getPassword(),
                authorities,
                employeeId,
                accountNonLocked,
                enabled);
    }
}
