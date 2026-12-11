package br.com.fiap.oficina.integration;

import br.com.fiap.oficina.infrastructure.config.UsuarioAdminInitializer;
import io.jsonwebtoken.Jwts;
import io.jsonwebtoken.io.Decoders;
import io.jsonwebtoken.security.Keys;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.transaction.annotation.Transactional;
import java.time.Instant;
import java.util.Date;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest(properties = {
    "spring.datasource.url=${TEST_DATABASE_URL:jdbc:h2:mem:fase3;MODE=PostgreSQL;DB_CLOSE_DELAY=-1}",
    "spring.datasource.driver-class-name=${TEST_DATABASE_DRIVER:org.h2.Driver}",
    "spring.datasource.username=${TEST_DATABASE_USER:sa}",
    "spring.datasource.password=${TEST_DATABASE_PASSWORD:}",
    "oficina.security.cliente-secret=eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHg="
})
@AutoConfigureMockMvc
@Transactional
class FaseTresIntegrationTest {
    private static final String SECRET = "eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHg=";
    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired jakarta.persistence.EntityManager em;
    @MockitoBean UsuarioAdminInitializer initializer;

    private long cliente() {
        jdbc.update("INSERT INTO clientes (nome, cpf_cnpj, telefone, email) VALUES ('Teste', '52998224725', '11911111111', 'fase3@example.com')");
        return jdbc.queryForObject("SELECT id FROM clientes WHERE email = 'fase3@example.com'", Long.class);
    }
    private String token(long id, String audience, Instant expiration) {
        return Jwts.builder().subject(Long.toString(id)).issuer("oficina-clientes").audience().add(audience).and()
                .claim("perfil", "CLIENTE").issuedAt(Date.from(Instant.now()))
                .expiration(Date.from(expiration)).signWith(Keys.hmacShaKeyFor(Decoders.BASE64.decode(SECRET))).compact();
    }
    @Test
    void clienteNaoAcessaAdministracaoNemDadosDeOutroCliente() throws Exception {
        long id = cliente();
        String jwt = token(id, "oficina-api", Instant.now().plusSeconds(900));
        mvc.perform(get("/api/clientes").header("Authorization", "Bearer " + jwt)).andExpect(status().isUnauthorized());
        mvc.perform(post("/api/cliente/ordens-servico").header("Authorization", "Bearer " + jwt)
                .contentType("application/json").content("""
                {"clienteId":999999,"veiculoId":1,"servicos":[{"servicoId":1,"quantidade":1}]}
                """)).andExpect(status().isForbidden());
    }
    @Test
    void rejeitaClienteInativoTokenExpiradoEAudienceIncorreta() throws Exception {
        long id = cliente();
        for (String jwt : new String[]{token(id, "outro", Instant.now().plusSeconds(900)),
                token(id, "oficina-api", Instant.now().minusSeconds(10))}) {
            mvc.perform(get("/api/cliente/ordens-servico/1").header("Authorization", "Bearer " + jwt)).andExpect(status().isUnauthorized());
        }
        jdbc.update("UPDATE clientes SET ativo = FALSE WHERE id = ?", id);
        mvc.perform(get("/api/cliente/ordens-servico/1").header("Authorization", "Bearer " + token(id, "oficina-api", Instant.now().plusSeconds(900))))
                .andExpect(status().isUnauthorized());
    }
    @Test
    void administradorPodeRevogarAcessoSemExcluirHistorico() throws Exception {
        long id = cliente();
        mvc.perform(patch("/api/clientes/" + id + "/status")
                .with(org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user("admin").roles("ADMIN"))
                .contentType("application/json").content("{\"ativo\":false}"))
                .andExpect(status().isNoContent());
        em.flush();
        org.junit.jupiter.api.Assertions.assertEquals(false, jdbc.queryForObject("SELECT ativo FROM clientes WHERE id = ?", Boolean.class, id));
        mvc.perform(get("/api/cliente/ordens-servico/1").header("Authorization", "Bearer " + token(id, "oficina-api", Instant.now().plusSeconds(900))))
                .andExpect(status().isUnauthorized());
    }
    @Test
    void abreConsultaOrdemERegistraHistorico() throws Exception {
        long id = cliente();
        jdbc.update("INSERT INTO veiculos (placa, marca, modelo, ano, cliente_id) VALUES ('ABC1D23','Fiat','Uno',2020,?)", id);
        long veiculo = jdbc.queryForObject("SELECT id FROM veiculos WHERE placa = 'ABC1D23'", Long.class);
        jdbc.update("INSERT INTO servicos (nome,valor,tempo_estimado_minutos,ativo) VALUES ('Revisao',100,60,TRUE)");
        long servico = jdbc.queryForObject("SELECT MAX(id) FROM servicos", Long.class);
        String jwt = token(id, "oficina-api", Instant.now().plusSeconds(900));
        var result = mvc.perform(post("/api/cliente/ordens-servico").header("Authorization", "Bearer " + jwt)
                .header("X-Request-ID", "fase3-check").contentType("application/json")
                .content("{\"clienteId\":"+id+",\"veiculoId\":"+veiculo+",\"servicos\":[{\"servicoId\":"+servico+",\"quantidade\":1}]}"))
                .andExpect(status().isCreated()).andExpect(header().string("X-Request-ID", "fase3-check")).andReturn();
        String location = result.getResponse().getHeader("Location");
        mvc.perform(get(location).header("Authorization", "Bearer " + jwt)).andExpect(status().isOk());
        org.junit.jupiter.api.Assertions.assertEquals(1L, jdbc.queryForObject("SELECT COUNT(*) FROM historico_status_os WHERE ordem_id = (SELECT MAX(id) FROM ordens_servico)", Long.class));
        jdbc.update("INSERT INTO clientes (nome, cpf_cnpj, telefone, email) VALUES ('Outro', '11144477735', '11922222222', 'outro-fase3@example.com')");
        long outro = jdbc.queryForObject("SELECT id FROM clientes WHERE email = 'outro-fase3@example.com'", Long.class);
        mvc.perform(get(location).header("Authorization", "Bearer " + token(outro, "oficina-api", Instant.now().plusSeconds(900))))
                .andExpect(status().isNotFound());
    }
}
