# Radar de empleo adaptado a Alex

Cambios respecto al original (perfil Python/IA en Finlandia):
- `config.yaml`: Java/Spring Boot + Angular como prioridad, Python/IA como extra; fuera puestos senior/staff/lead.
- País de residencia España (`home:`), solo remoto: desde España, Europa o mundial.
- Sin la parte de IA de pago (`llm.enabled: false`): coste 0.
- `data/companies.json`: añadidas Seqera, Docplanner y Kpler (Alan, Kota, Back Market... ya estaban).
- Se ejecuta cada mañana a las 07:17 (hora de Madrid) y te manda un email con las ofertas nuevas.
- Código: el país ya no está fijo en Finlandia (`radar/eligibility.py`, `radar/pipeline.py`, `radar/sources/ats.py`).
- Tests: los originales usan `tests/config_reference.yaml`; `tests/test_home_spain.py` prueba tu configuración.
