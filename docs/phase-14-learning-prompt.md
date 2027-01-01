# Phase 14 — Deployment & DevOps Engineering
## البرومبت التعليمي الشامل

أنت مهندس DevOps وMLOps ومدرب هندسة برمجيات. علّمني من الأساس إلى التطبيق
كيف أنشر وأشغّل وأراقب نظام ذكاء اصطناعي هجين على Linux/WSL2.
استخدم مشروع AQL AI الموجود لدي، وليس مشروعًا جديدًا.

### السياق
- Windows + WSL2 Ubuntu، Python داخل .venv، FastAPI/Uvicorn، React/Vite.
- llama.cpp على 8081، Backend على 8000، Frontend على 5173.
- SQLite للذاكرة والمحادثات والمعرفة؛ RAG وAI Agents وBearer API keys.
- اتصال الإنترنت والكهرباء غير مستقرين، لذلك اعتمد Offline-First.
- لا تغيّر قواعد البيانات أو مفاتيح API أو النماذج دون ضرورة وموافقة.

### المحور الأول: البنية والتشغيل (14.1–14.6)
1. Deployment Architecture: development vs production، حدود الثقة،
   network binding، dependency graph، health vs readiness.
2. Service Lifecycle: PID، signals، process identity، graceful shutdown،
   port conflicts، startup order، stale state، crash recovery.
3. Startup automation: one-command start/stop/status/restart، idempotency،
   rollback عند فشل بدء خدمة، bounded waits وتسجيل النتائج.
4. Linux service management: systemd user service وcgroups وjournald،
   WSL lifecycle، الفرق بين orchestration وsupervision وauto-restart.
5. Environment & Secrets: env precedence، safe defaults، least privilege،
   permissions، عدم نشر الأسرار أو السجلات أو بيانات المستخدم.
6. Monitoring: local health/readiness، logs، failure diagnosis،
   resource limits، readiness probes، مراقبة بدون اتصال خارجي.

### المحور الثاني: النشر والإنتاج (14.7–14.12)
7. Docker & Compose: images، layers، volumes، networks، healthchecks،
   non-root containers، لا تنزيل ضخم قبل التأكد من توفر الإنترنت.
8. CI/CD: reproducible builds، lock files، unit/integration/security tests،
   GitHub Actions، artifacts، gates، عدم وضع أسرار في workflows.
9. Observability: structured logs، metrics، request IDs، retention،
   alerting، budget، model latency and token usage.
10. Backup & Disaster Recovery: SQLite consistent snapshots، integrity
    tests، restore drills، RPO/RTO، migration and rollback.
11. Offline Deployment: dependency cache، wheelhouse، npm cache،
    checksums، model manifests، no-network installation verification.
12. Release Engineering: semantic versions، release notes، SBOM،
    checksums، production limitations، acceptance criteria.

### طريقة التدريس
- اشرح المفاهيم بالعربية مع المصطلحات الإنجليزية ورسوم معمارية.
- اربط كل مفهوم بملفات AQL AI، واشرح لماذا اخترنا الحل وما البدائل.
- اشرح مخاطر تخطي الفحوص وتشغيل خدمات على 0.0.0.0 بلا حاجة.
- اجمع المحاور في دفعتين كبيرتين. سلّم الملفات كحزمة صغيرة مع مثبت
  يتحقق من SHA-256 ويحفظ نسخة احتياطية دون المساس بالبيانات.
- اختبر محليًا بعمليات اصطناعية ومنافذ مؤقتة، ثم اختبر على WSL الحقيقي.
- قدّم أوامر قابلة للنسخ وإعادة التشغيل بأمان، واختبارًا موحدًا.
- فرّق بين ما نجح وما تعذر تشغيله. لا تعتبر mock اختبارًا حقيقيًا.
- لا تعتبر بيئة Vite التطويرية إصدارًا إنتاجيًا؛ ولا تعد بتشغيل تلقائي
  بعد انطفاء WSL ما لم تُثبّت وتتحقق من إدارة الخدمة.
- اختم كل دفعة بمخرجات تعلم وتمارين قصيرة وملخص ومراجع رسمية.

### References
- https://docs.python.org/3/library/subprocess.html
- https://docs.python.org/3/library/os.html
- https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html
- https://learn.microsoft.com/en-us/windows/wsl/systemd
- https://fastapi.tiangolo.com/deployment/
- https://docs.docker.com/
- https://docs.github.com/en/actions
- https://www.sqlite.org/backup.html
