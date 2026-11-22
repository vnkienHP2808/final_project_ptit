package com.smallbizmanager.backend.config;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.Set;

import org.junit.jupiter.api.Test;
import org.springframework.boot.context.properties.bind.Binder;
import org.springframework.boot.env.YamlPropertySourceLoader;
import org.springframework.core.env.StandardEnvironment;
import org.springframework.core.io.ClassPathResource;

// The real application.yaml must bind both kinds' roles and the retry delays (comma defaults -> List)
class AiActionPropertiesBindingTest {

    @Test
    void applicationYamlBindsRolesAndRetryDelays() throws Exception {
        StandardEnvironment env = new StandardEnvironment();
        new YamlPropertySourceLoader().load("application", new ClassPathResource("application.yaml"))
                .forEach(env.getPropertySources()::addLast);
        AiActionProperties props = Binder.get(env).bind("ai.actions", AiActionProperties.class).get();

        assertThat(props.allows("set_product_tax_category", Set.of("ACCOUNTANT"))).isTrue();
        assertThat(props.allows("set_product_tax_category", Set.of("SALES"))).isFalse();
        assertThat(props.allows("update_company_tax_profile", Set.of("ADMIN"))).isTrue();
        assertThat(props.allows("update_company_tax_profile", Set.of("ACCOUNTANT"))).isFalse();
        assertThat(props.allows("unknown_kind", Set.of("OWNER"))).isFalse();
        assertThat(props.getResultRetryDelaysMs()).containsExactly(500L, 1000L, 2000L);
    }
}
