import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  vus: 3,
  duration: '20s',
  thresholds: {
    checks: ['rate==1'],
    http_req_failed: ['rate==0'],
    http_req_duration: ['p(95)<1000'],
  },
};

export default function () {
  const response = http.get('http://api:8000/tasks');
  check(response, { 'task list returns HTTP 200': (r) => r.status === 200 });
  sleep(1);
}

export function handleSummary(data) {
  return { '/reports/k6.json': JSON.stringify(data, null, 2) };
}
