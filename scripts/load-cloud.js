import http from 'k6/http';
import { check } from 'k6';
export const options = {
  scenarios: { consulta: { executor: 'constant-arrival-rate', rate: 20, timeUnit: '1s', duration: '4m', preAllocatedVUs: 5, maxVUs: 20 } },
  thresholds: { http_req_failed: ['rate<0.01'], http_req_duration: ['p(95)<2000'] },
};
export default function () {
  const response = http.get(`${__ENV.API_URL.replace(/\/$/, '')}/api/cliente/ordens-servico/${__ENV.ORDEM_ID}`,
    { headers: { Authorization: `Bearer ${__ENV.CLIENT_TOKEN}` } });
  check(response, { 'consulta autorizada': r => r.status === 200 });
}
