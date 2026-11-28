# ECO_ROUTE Backend Kuralları

1. Yalnızca `backend/` klasörü içinde çalış. `mobile/` klasörüne, kök `.gitignore` ve kök `README.md` dosyalarına ASLA dokunma.
2. Mimari: Python + FastAPI Modüler Monolit (`containers`, `measurements`, `reports`, `routing`), Pragmatik Katmanlı Mimari (`router` / `service` / `repository`) + `MatrixProvider` Adapter deseni.
3. Kilitli API sözleşmesindeki (`backend/readme.md` ve `plan.md`) endpoint yollarını ve JSON alan adlarını mobil ekibin onayı olmadan değiştirme.
4. Geliştirme ortamında CORS tüm origin'lere (`*`) açık olmalıdır.
