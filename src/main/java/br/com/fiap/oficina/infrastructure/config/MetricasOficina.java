package br.com.fiap.oficina.infrastructure.config;

import br.com.fiap.oficina.domain.ordemservico.StatusOrdemServico;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;
import java.time.LocalDate;
import java.sql.Timestamp;

@Component
public class MetricasOficina {
    public MetricasOficina(MeterRegistry registry, JdbcTemplate jdbc) {
        Gauge.builder("oficina.ordens.dia", jdbc, db -> db.queryForObject(
                "SELECT COUNT(*) FROM ordens_servico WHERE data_criacao >= ?", Long.class,
                Timestamp.valueOf(LocalDate.now(java.time.ZoneOffset.UTC).atStartOfDay())))
                .description("Ordens criadas no dia UTC, persistidas no banco").register(registry);
        Gauge.builder("oficina.integracoes.pendentes", jdbc, db -> db.queryForObject(
                "SELECT COUNT(*) FROM notificacoes WHERE enviada_em IS NULL", Long.class)).register(registry);
        Gauge.builder("oficina.integracoes.falhas", jdbc, db -> db.queryForObject(
                "SELECT COUNT(*) FROM notificacoes WHERE enviada_em IS NULL AND tentativas > 0", Long.class)).register(registry);
        for (var status : StatusOrdemServico.values()) {
            Gauge.builder("oficina.status.duracao.media.segundos", jdbc, db -> {
                var durations = db.query("SELECT inicio, fim FROM historico_status_os WHERE status = ? AND fim >= ?",
                        (rs, row) -> (rs.getTimestamp(2).getTime() - rs.getTimestamp(1).getTime()) / 1000.0,
                        status.name(), Timestamp.from(java.time.Instant.now().minusSeconds(86400)));
                return durations.stream().mapToDouble(Double::doubleValue).average().orElse(0);
            }).tag("status", status.name()).description("Média dos períodos concluídos nas últimas 24 horas").register(registry);
        }
    }
}
