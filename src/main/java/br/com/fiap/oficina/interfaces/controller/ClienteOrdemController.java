package br.com.fiap.oficina.interfaces.controller;

import br.com.fiap.oficina.application.dto.ordemservico.OrdemServicoRequest;
import br.com.fiap.oficina.application.dto.ordemservico.OrdemServicoResponse;
import br.com.fiap.oficina.application.service.OrdemServicoService;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;
import java.net.URI;

@RestController
@RequestMapping("/api/cliente/ordens-servico")
@RequiredArgsConstructor
public class ClienteOrdemController {
    private final OrdemServicoService ordens;

    @PostMapping
    public ResponseEntity<OrdemServicoResponse> criar(Authentication auth, @Valid @RequestBody OrdemServicoRequest request) {
        if (!request.clienteId().equals(auth.getPrincipal())) throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        var response = ordens.criar(request);
        return ResponseEntity.created(URI.create("/api/cliente/ordens-servico/" + response.id())).body(response);
    }

    @GetMapping("/{id}")
    public OrdemServicoResponse consultar(Authentication auth, @PathVariable Long id) {
        var ordem = ordens.buscarEntidadePorId(id);
        if (!ordem.getCliente().getId().equals(auth.getPrincipal())) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        return ordens.buscarPorId(id);
    }
}
