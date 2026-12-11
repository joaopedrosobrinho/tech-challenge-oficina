package br.com.fiap.oficina.infrastructure.security;

import io.jsonwebtoken.Jwts;
import io.jsonwebtoken.io.Decoders;
import io.jsonwebtoken.security.Keys;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;
import org.springframework.web.filter.OncePerRequestFilter;
import java.io.IOException;
import java.util.List;

@Configuration
public class ClienteSecurityConfig {
    @Bean
    @Order(2)
    SecurityFilterChain clienteSecurity(HttpSecurity http, JdbcTemplate jdbc,
            SecurityErrorHandler errors,
            @Value("${oficina.security.cliente-secret:}") String secret) throws Exception {
        var filter = new OncePerRequestFilter() {
            @Override
            protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response,
                    FilterChain chain) throws IOException, ServletException {
                String header = request.getHeader("Authorization");
                if (header != null && header.startsWith("Bearer ") && !secret.isBlank()) {
                    try {
                        var claims = Jwts.parser().verifyWith(Keys.hmacShaKeyFor(Decoders.BASE64.decode(secret)))
                                .requireIssuer("oficina-clientes").requireAudience("oficina-api")
                                .require("perfil", "CLIENTE").build()
                                .parseSignedClaims(header.substring(7)).getPayload();
                        if (claims.getExpiration() == null || claims.getIssuedAt() == null) throw new IllegalArgumentException();
                        long id = Long.parseLong(claims.getSubject());
                        if (!Boolean.TRUE.equals(jdbc.queryForObject("SELECT ativo FROM clientes WHERE id = ?", Boolean.class, id)))
                            throw new IllegalArgumentException();
                        SecurityContextHolder.getContext().setAuthentication(new UsernamePasswordAuthenticationToken(
                                id, null, List.of(new SimpleGrantedAuthority("ROLE_CLIENTE"))));
                    } catch (RuntimeException invalid) {
                        SecurityContextHolder.clearContext();
                        response.setStatus(401);
                        response.setContentType("application/json");
                        response.getWriter().write("{\"mensagem\":\"Token de cliente inválido\"}");
                        return;
                    }
                }
                chain.doFilter(request, response);
            }
        };
        return http.securityMatcher("/api/cliente/**")
                .csrf(AbstractHttpConfigurer::disable)
                .sessionManagement(s -> s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
                .exceptionHandling(e -> e.authenticationEntryPoint(errors).accessDeniedHandler(errors))
                .authorizeHttpRequests(a -> a.anyRequest().hasRole("CLIENTE"))
                .addFilterBefore(filter, UsernamePasswordAuthenticationFilter.class).build();
    }
}
