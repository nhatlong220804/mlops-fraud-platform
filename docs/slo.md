# SLO — fraud scoring service

| SLI | Definition | SLO | Measured |
|---|---|---|---|
| Availability | successful `/score` responses / total | 99.5% monthly | 100% in the M4 load test |
| Latency p95 | request duration | ≤ 150 ms | 118 ms at 607 req/s |
| Latency p99 | request duration | ≤ 300 ms | not measured separately |
| Error rate | 5xx / total | < 0.5% | 0% |
| Degraded share | responses with `degraded: true` | < 2% | not measured in production |
| Model freshness | days since last production promotion | ≤ 30 days | 0 at release |

## Error budget

At 99.5% availability over 30 days, the budget is **3 h 36 m** of unavailability.
A p95 breach burns budget at the rate the breach lasts; two consecutive hours above 150 ms
exhausts more than half of it.

## Alert rules (proposed)

| Condition | Window | Severity |
|---|---|---|
| 5xx rate > 1% | 5 min | page |
| p95 > 200 ms | 10 min | page |
| `degraded` share > 10% | 15 min | ticket |
| Promotion rejected twice in a row | daily | ticket |
| PSI > 0.25 on any top-10 feature | daily | ticket |

## What is not measured yet

- No Prometheus endpoint on the service, so these rules are proposals, not configuration.
- The load test is external and manual; there is no continuous latency SLI.
- The availability number comes from one synthetic run, not from production traffic.
