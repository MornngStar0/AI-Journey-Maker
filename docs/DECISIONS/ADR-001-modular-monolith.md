# ADR-001: Modular Monolith Backend Architecture

- **Status:** Accepted
- **Context:** A small engineering team must deliver a cohesive multi-domain SaaS (auth, orgs, capture, media, AI, workflows, exports) without distributed-systems overhead.
- **Decision:** Implement `services/api` as a FastAPI Modular Monolith with strict module boundaries under `app/modules/<domain>/` (`router.py`, `service.py`, `repository.py`, `schemas.py`) paired with Celery worker queues (`services/worker`) for compute/I/O-heavy stages.
- **Consequences:** Single deployable API artifact, ACID transactions across domain boundaries, and clean horizontal scaling of workers per queue. Individual modules can be extracted later if needed.
