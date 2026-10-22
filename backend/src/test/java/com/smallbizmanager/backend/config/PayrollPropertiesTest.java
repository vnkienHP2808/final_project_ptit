package com.smallbizmanager.backend.config;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.boot.context.properties.bind.Bindable;
import org.springframework.boot.context.properties.bind.Binder;
import org.springframework.boot.context.properties.source.ConfigurationPropertySources;
import org.springframework.boot.env.YamlPropertySourceLoader;
import org.springframework.core.env.MapPropertySource;
import org.springframework.core.env.MutablePropertySources;
import org.springframework.core.env.PropertySource;
import org.springframework.core.io.ClassPathResource;

import com.smallbizmanager.backend.enums.Region;

class PayrollPropertiesTest {

    @Test
    void bindDuThamSoTuApplicationYaml() throws Exception {
        YamlPropertySourceLoader loader = new YamlPropertySourceLoader();
        List<PropertySource<?>> sources = loader.load("application",
                new ClassPathResource("application.yaml"));

        MutablePropertySources propertySources = new MutablePropertySources();
        // Binder trực tiếp không resolve placeholder ${PAYROLL_REGION:I}; test cố định vùng I.
        propertySources.addFirst(new MapPropertySource("test-overrides",
                Map.of("payroll.region", "I")));
        sources.forEach(propertySources::addLast);

        PayrollProperties properties = new Binder(
                ConfigurationPropertySources.from(propertySources))
                .bind("payroll", Bindable.of(PayrollProperties.class))
                .get();

        assertEquals(Region.I, properties.getRegion());
        assertEquals(0, new BigDecimal("5310000")
                .compareTo(properties.minimumWage(Region.I)));
        assertEquals(0, new BigDecimal("0.095")
                .compareTo(properties.getInsurance().getBhxhBhytRate()));
        assertEquals(0, new BigDecimal("15500000")
                .compareTo(properties.getTax().getSelfDeduction()));
        assertEquals(5, properties.getTax().getBrackets().size());
        assertNull(properties.getTax().getBrackets().get(4).getUpTo());
        assertEquals(0, new BigDecimal("1.5")
                .compareTo(properties.getOvertime().getNormalRate()));
        assertEquals(0, new BigDecimal("8")
                .compareTo(properties.getWork().getHoursPerDay()));
    }
}
