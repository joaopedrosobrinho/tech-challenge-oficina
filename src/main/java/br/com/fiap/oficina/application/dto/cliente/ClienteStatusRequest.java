package br.com.fiap.oficina.application.dto.cliente;

import jakarta.validation.constraints.NotNull;

public record ClienteStatusRequest(@NotNull Boolean ativo) {}
