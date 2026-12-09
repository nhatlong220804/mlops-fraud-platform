# P3 — MLOps Platform (Fraud Model Lifecycle)

**Repo:** `mlops-fraud-platform`
**Thời lượng:** 3 tuần (tuần 10–12)
**Vai trò:** MLOps / Platform Engineer (solo)
**Quan hệ với P1:** P1 là **model + API**; P3 là **vòng đời**: build → test → registry → deploy → monitor → drift → retrain → rollback.

> Cách làm đúng: **không viết lại P1**. P3 import P1 như một package (`fraud-detection-platform`) hoặc copy image P1 và bọc hạ tầng quanh nó. Điều này chứng minh bạn hiểu tách biệt model code và platform code.

---

## 1. Project charter

### Vision
Một nền tảng nhỏ nhưng **đầy đủ vòng đời** cho model fraud:
- mỗi commit → CI → image → registry;
- deploy **canary** có rollback tự động;
- monitor **latency, error, drift, delayed-label performance**;
- **retrain có cổng đánh giá** (không tự động promote model tệ).

### Người dùng
- ML engineer: cần biết model nào đang chạy, vì sao.
- On-call: cần runbook + alert + rollback 1 lệnh.

### Non-goals
- Không xây Kubernetes cluster thật (dùng Azure Container Apps / docker-compose + kind nếu cần).
- Không làm feature store đầy đủ (chỉ chứng minh point-in-time correctness ở mức nhỏ).
- Không multi-tenant, không RBAC phức tạp.
- Không SOTA model; P3 đo **quy trình**, không đo model.

### Success metrics
| Metric | Target |
|---|---|
| Deploy frequency | ≥ 1/ngày (trong tuần cuối) |
| Lead time commit → deploy | ≤ 15 phút |
| MTTR (rollback) | ≤ 5 phút |
| p95 latency | ≤ P1 baseline + 20% |
| Error rate | < 0.5% |
| Drift alert latency | ≤ 1 giờ sau batch |
| Cost/1k predictions | đo và báo cáo |
| Retrain gate | 100% lần promote đi qua eval gate |

---

## 2. Tư duy thiết kế

### First principles
- Model không phải sản phẩm; **vòng lặp cập nhật model** mới là sản phẩm.
- Mọi thứ chạy được phải **tái lập được**: code + data + config + seed + image digest.
- Deploy an toàn = **giảm blast radius** (canary) + **phát hiện sớm** (metric) + **quay lại nhanh** (rollback).
- Drift không phải lỗi; **không phát hiện drift** mới là lỗi.
- Model tệ hơn baseline thì **không được promote**, dù pipeline xanh.

### Inversion — làm sao để platform fail?
- CI xanh nhưng image không chạy (thiếu test smoke).
- Deploy thẳng 100% traffic → sự cố ảnh hưởng toàn bộ.
- Model mới tệ hơn nhưng vẫn promote vì "pipeline pass".
- Drift alert bắn quá nhiều → on-call tắt alert.
- Rollback cần 30 phút vì không biết version nào đang chạy.
- Không có lineage → không biết model được train từ data nào.

### MECE
- **Build**: CI, test, lint, image, SBOM/scan.
- **Artifact**: model registry, versioning, stage (staging/production), lineage.
- **Deploy**: IaC, canary/shadow, traffic split, rollback.
- **Observe**: metric, log, trace, dashboard, SLO, alert.
- **Data/Model quality**: drift, delayed label, eval gate.
- **Governance**: model card, approval, audit trail, cost.

### Pre-mortem
- Sự cố 3h sáng, không ai biết rollback → viết runbook + test rollback.
- Drift report đúng nhưng không ai đọc → alert phải gắn hành động.
- Retrain chạy đêm, sáng ra model tệ → eval gate chặn promote.
- Cost tăng gấp 5 vì autoscale sai → đo cost/1k, đặt budget alert.

### Constraints
- 3 tuần, solo, ~5h/ngày.
- Ngân sách cloud nhỏ: ưu tiên docker-compose local + Azure Container Apps free/consumption; tắt tài nguyên sau demo.
- Không có team on-call thật → mô phỏng incident.

---

## 3. Architecture

```
Dev ──► GitHub PR
          │
          ▼
   GitHub Actions CI
   lint → unit → integration → build image → smoke test → scan
          │
          ▼
   GHCR (image digest)  ──►  MLflow Registry (model version + stage)
          │                            │
          ▼                            ▼
   Deploy (ACA / compose)  ◄──  Release pipeline (canary)
          │
          ├──► Canary 10% traffic ──► metric gate ──► 100%
          │                              │
          │                              └── fail → auto rollback
          ▼
   Prometheus + Grafana
     - latency, error rate, RPS
     - prediction distribution
     - drift (Evidently) → report + alert
          │
          ▼
   Retrain job (scheduled/triggered)
     - train on new window
     - eval gate: PR-AUC, recall@1%FPR vs production
     - pass → register staging → canary → promote
     - fail → keep production, log reason
```

### Thành phần
```
infra/
  terraform/ or bicep/       # IaC cho ACA + registry + monitoring
  docker-compose.yml         # local full stack
.github/workflows/
  ci.yml
  release.yml
  retrain.yml
platform/
  registry.py                # MLflow wrapper: register, promote, rollback
  deploy.py                  # canary traffic split, health check
  gate.py                    # eval gate logic
  drift.py                   # Evidently report + threshold
monitoring/
  prometheus.yml
  grafana/dashboards/*.json
  alerts.yml
jobs/
  retrain.py
  backfill.py
docs/
  runbook.md
  slo.md
  adr/
  incident_postmortem.md
```

---

## 4. Data & model

- Dùng lại dataset P1 (IEEE-CIS sample) + thêm **time windows** để mô phỏng drift.
- Tạo 3 cửa sổ: `train_2023`, `valid_2024`, `test_2024H2`; sau đó "drift" bằng cách thay đổi phân phối amount/merchant ở một cửa sổ.
- Model: dùng lại P1 (XGBoost + calibration). P3 không tune model.
- Delayed label: mô phỏng label về sau 7 ngày → đo metric trễ, không giả vờ có label tức thì.

---

## 5. 3-week execution

### Week 10 — IaC, CI, registry, versioning, orchestration

**Tasks**

**Trước khi code:** viết draft `docs/design/001-release-pipeline.md` — registry stages, canary gate, rollback path, drift → retrain, failure modes. Không viết workflow YAML trước khi mục 5.2/5.4 xong.

1. Tách P1 thành package cài được (`pip install -e ../fraud-detection-platform`) hoặc dùng image P1 làm base.
2. `ci.yml`: ruff → pytest → build image → **smoke test container** (gọi `/health`, `/score`) → push GHCR với tag = git sha + digest.
3. MLflow server (docker-compose) + `registry.py`: `register(model, metrics, data_version)`, `promote(version, stage)`, `rollback(stage)`.
4. Ghi lineage: `data_version` (hash manifest), `git_sha`, `image_digest`, `params`, `metrics`.
5. IaC: Terraform/Bicep tạo resource group, container app, log analytics, alert rule. `terraform plan` chạy được, `apply` chỉ khi có credential.
6. Orchestration: Prefect hoặc cron job cho `retrain.py` với retry/backfill/idempotent (dùng `run_id`).
7. `docs/slo.md`: định nghĩa SLI/SLO/error budget.

**Acceptance**
- PR mở → CI chạy → image lên GHCR → smoke test pass.
- `python -m platform.registry list` hiển thị version + stage + metric.
- `terraform plan` không lỗi.
- Retrain job chạy local, idempotent (chạy 2 lần không tạo rác).

### Week 11 — Canary/shadow, monitoring, drift, retrain gate

**Tasks**
1. `deploy.py`: deploy version mới với **canary 10%**, health check, đợi N phút, đọc metric.
2. Metric gate: error rate, p95, prediction distribution; fail → **auto rollback** về version trước (ghi log + postmortem entry).
3. Shadow mode: version mới nhận traffic copy, không trả kết quả; so sánh score distribution với production.
4. Prometheus metric: `prediction_latency`, `prediction_errors`, `score_histogram`, `model_version_info`.
5. Grafana dashboard: 4 hàng — traffic/latency/error, score distribution, drift, version timeline.
6. Drift: Evidently report theo batch; ngưỡng PSI/KS; alert khi vượt.
7. Delayed-label performance job: join label về sau, tính PR-AUC theo ngày, alert khi giảm.
8. `gate.py`: so sánh candidate vs production trên test window; điều kiện promote (PR-AUC không giảm > 1 điểm, recall@1%FPR không giảm > 2 điểm, latency không tăng > 20%).

**Acceptance**
- Demo canary: deploy version "tệ" (cố ý) → gate fail → rollback tự động, có log.
- Dashboard hiển thị đủ 4 nhóm metric.
- Drift report tạo ra từ batch có drift giả lập.
- Bảng: candidate vs production, quyết định promote/rollback.

### Week 12 — Chaos, security, cost, governance, docs

**Tasks**
**Spec:** điền mục **"Spec vs reality"** trong design doc; viết 3 ADR: registry/lineage, canary vs shadow, retrain trigger.
1. Chaos: kill container, inject latency, tắt Redis/DB → đo MTTR, ghi `docs/incident_postmortem.md`.
2. Security: secret management (GitHub Secrets + ACA secrets), image scan (Trivy), auth cho endpoint, rate limit.
3. Cost: đo cost/1k prediction; autoscale rule; budget alert.
4. Governance: model card auto-generate từ registry; approval step (manual gate) trước production; audit log.
5. So sánh **canary vs shadow**: bảng ưu/nhược, số liệu phát hiện sự cố.
6. Runbook: rollback 1 lệnh, kiểm tra version đang chạy, xử lý drift alert, retrain khẩn.
7. README + architecture + ADR + demo video.
8. Tag `v0.1.0`; release notes.

**Acceptance**
- Rollback demo ≤ 5 phút, có video/log.
- Chaos report có MTTR thật.
- Cost/1k + budget alert hoạt động.
- Model card sinh tự động, có approval.
- README đọc 30 giây hiểu.

---

## 6. Depth checklist

### L1 Core
- [ ] CI/CD từ commit → deploy.
- [ ] MLflow registry + stage.
- [ ] Docker + deploy.
- [ ] Prometheus/Grafana.

### L2 Rigor
- [ ] IaC (Terraform/Bicep).
- [ ] Versioning + lineage (data → model → deploy).
- [ ] Orchestration có retry/backfill/idempotent.
- [ ] Online/offline feature consistency + point-in-time (mức nhỏ).
- [ ] Canary, shadow, blue-green; rollback tự động.
- [ ] SLO/error budget + alert.
- [ ] Drift data + delayed-label performance.
- [ ] Retrain policy: trigger, eval gate, promote/rollback.
- [ ] Chaos: kill pod, latency, dependency down; MTTR.
- [ ] Security: secrets, scan, auth, rate limit.
- [ ] Cost/1k, autoscale.
- [ ] Governance: model card, approval, audit.

### L4 chọn 1
- [ ] So sánh thống kê canary vs shadow (phát hiện sự cố, chi phí, độ trễ phát hiện).
- [ ] Mô phỏng retraining policy drift-trigger vs schedule (số lần retrain, chi phí, metric).
- [ ] Tối ưu cost/latency serving (batch, cache, ONNX, autoscale).

---

## 7. Metrics & cách đo

| Metric | Cách đo |
|---|---|
| Deploy frequency | đếm từ GitHub Actions release |
| Lead time | timestamp commit → deploy success |
| MTTR | timestamp alert → rollback success |
| p95/p99 | Prometheus histogram |
| Error rate | 5xx / total |
| Drift alert latency | timestamp batch → alert |
| Cost/1k | (compute + registry + storage) / predictions × 1000 |
| Gate pass rate | số candidate pass / tổng candidate |

---

## 8. QA / test plan

- **CI tests**: unit cho gate logic, registry promote/rollback, drift threshold.
- **Smoke test container**: `/health`, `/score` với payload mẫu, assert schema.
- **Integration**: docker-compose full stack, chạy 1 prediction end-to-end.
- **Contract**: response schema không đổi giữa version.
- **Chaos**: script `make chaos` kill service, đo recovery.
- **Security**: Trivy scan fail nếu CVE critical; test auth 401/403; test rate limit 429.
- **Rollback drill**: chạy định kỳ, ghi thời gian.
- **Data test**: manifest hash khớp, không train trên test window.

Artifacts: `docs/test_plan.md`, `docs/runbook.md`, `docs/incident_postmortem.md`, `docs/model_card.md`, `docs/slo.md`.

---

## 9. GitHub / CI/CD

### Repo tree
```
mlops-fraud-platform/
  README.md
  Makefile
  docker-compose.yml
  .github/workflows/
    ci.yml
    release.yml
    retrain.yml
  infra/
  platform/
  monitoring/
  jobs/
  tests/
  docs/
  reports/
```

### Workflows
| Workflow | Trigger | Việc |
|---|---|---|
| `ci.yml` | PR, push main | lint, test, build, smoke, scan |
| `release.yml` | tag `v*` | push GHCR, deploy canary, gate, promote/rollback |
| `retrain.yml` | schedule + manual | train, eval gate, register staging |

### Environments
- `staging`: auto deploy từ main.
- `production`: cần approval (GitHub Environment protection).

---

## 10. Risks / pre-mortem

| Rủi ro | Cách tránh |
|---|---|
| CI xanh, app chết | smoke test container bắt buộc |
| Deploy hỏng toàn bộ | canary 10% + auto rollback |
| Model tệ vẫn lên prod | eval gate + approval |
| Alert fatigue | ngưỡng có cơ sở, gộp alert, gắn runbook |
| Không rollback được | test rollback mỗi tuần, ghi MTTR |
| Cost vượt | budget alert + autoscale có giới hạn |
| Phụ thuộc P1 | pin version P1, không sửa P1 trong P3 |
| Scope creep | 3 tuần cứng; bỏ L4 nếu trễ |

---

## 11. Superpowers workflow

- `brainstorming`: chốt SLO, gate threshold, phạm vi platform.
- `writing-plans`: plan này → task 1–2h.
- `test-driven-development`: gate logic, registry, drift threshold phải có test trước.
- `systematic-debugging`: incident mô phỏng → tìm root cause, viết postmortem.
- `requesting-code-review`: review workflow YAML + IaC trước merge.
- `verification-before-completion`: chạy rollback drill + chaos trước khi báo xong.
- `finishing-a-development-branch`: merge, tag, release.

---

## 12. Spec track — lợi thế IS (bắt buộc)

Chi tiết + checklist: `projects/SPEC_TRACK.md`.

| Artifact | Đường dẫn | Viết khi | Xong khi |
|---|---|---|---|
| Design doc | `docs/design/001-release-pipeline.md` | Week 10 (draft) | registry stages, canary gate, rollback path, drift→retrain, failure modes |
| Spec vs reality | cùng file, mục 10 | Week 12 | mỗi dòng có "spec said / reality / change / ADR" |
| ADR 001 | `docs/adr/001-registry-lineage.md` | Week 10 | lineage data → model → deploy |
| ADR 002 | `docs/adr/002-canary-vs-shadow.md` | Week 11 | bảng so sánh + số phát hiện sự cố |
| ADR 003 | `docs/adr/003-retrain-trigger.md` | Week 11 | ngưỡng gate + bằng chứng chặn model tệ |
| SLO | `docs/slo.md` | Week 10 | SLI, SLO, error budget |
| Runbook | `docs/runbook.md` | Week 12 | rollback 1 lệnh, xử lý drift, retrain khẩn |
| Postmortem | `docs/incident_postmortem.md` | Week 12 | timeline, root cause, hành động |

Điểm khác biệt của P3: spec ở đây là **hợp đồng vận hành** — nếu on-call không làm theo
được thì spec sai, không phải on-call sai.

---

## 13. CV / interview

### CV bullets (điền số thật)
```
MLOps Platform for Fraud Model — GitHub Actions, MLflow, Docker, Azure, Prometheus
- Automated lint/test/build/smoke/scan and image publishing to GHCR; lead time
  commit → deploy xx minutes.
- Versioned models in MLflow registry with staging/production stages and full
  lineage (data hash, git sha, image digest).
- Deployed FastAPI scoring with 10% canary + automated rollback gated on error
  rate, p95 and PR-AUC; rollback MTTR xx minutes.
- Added Evidently drift + delayed-label monitoring with alerts; retraining job
  gated by PR-AUC/recall checks; cost $0.0xx per 1k predictions.
- Chaos-tested container kill and dependency latency; wrote SLOs and runbook.
```

### Câu hỏi phỏng vấn
- Canary vs shadow? Khi nào dùng cái nào?
- Data drift vs concept drift? Đo bằng gì?
- Retrain trigger nào? Gate gồm metric gì, ngưỡng bao nhiêu?
- Rollback model thế nào nếu registry không giữ image cũ?
- p95 tăng do đâu? Cách tìm?
- Cost/1k prediction tính thế nào?
- Làm sao đảm bảo train/serve consistency?
- SLO đặt bao nhiêu, error budget dùng thế nào?

---

## 14. Definition of Done

- [ ] `docker compose up` chạy full stack local (API + MLflow + Prometheus + Grafana).
- [ ] CI xanh, image lên GHCR.
- [ ] Canary + auto rollback demo có log.
- [ ] Drift report + alert hoạt động.
- [ ] Retrain job + eval gate chặn model tệ (có bằng chứng).
- [ ] Chaos report có MTTR.
- [ ] Cost/1k + budget alert.
- [ ] Model card + runbook + SLO.
- [ ] README 30 giây hiểu, có sơ đồ + số.
- [ ] Tag `v0.1.0`.
- [ ] Design doc có "Spec vs reality"; 3 ADR accepted; SLO + runbook khớp với gate thật.
