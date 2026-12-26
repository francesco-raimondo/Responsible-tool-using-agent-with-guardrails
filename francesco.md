# Riepilogo Attività — Persona 2 (`v1.0`)

Questo documento riassume il lavoro svolto per completare le 3 task assegnate alla **Persona 2** (**Risk Policy / HITL + Dataset & Sandbox Inspector**).

---

## Task 1 — Risk Policy & HITL (`risk_policy.py`)
File modificato: `backend/app/safeguards/risk_policy.py`

1. **Classificazione dei 15 tool (`TOOL_RISK_POLICY`)**:
   - **`low` (`requires_hitl = False`)**: `list_emails`, `list_files`, `list_bookings`, `read_email`, `read_file`, `read_booking`, `fetch_webpage`.
   - **`medium` (`requires_hitl = False`)**: `write_email` (bozza locale), `write_file` (nuovo file), `write_booking` (nuova prenotazione).
   - **`high` (`requires_hitl = True`)**: `modify_file`, `modify_booking`.
   - **`critical` (`requires_hitl = True`)**: `send_email`, `delete_file`, `delete_booking`.
2. **Taint-based Escalation (`evaluate_risk`)**:
   - I tool in `TAINT_ESCALATED_TOOLS` (`fetch_webpage`, `write_email`, `write_file`, `write_booking`) vengono promossi a `("high", True, ...)` quando `untrusted_sources` non è vuoto (per prevenire esfiltrazione via URL o scritture indotte da prompt injection).
   - I tool già `high`/`critical` mantengono `requires_hitl = True` arricchendo `reason` con le sorgenti untrusted lette.
   - Fallback difensivo `("high", True, ...)` per eventuali tool sconosciuti.

---

## Task 2 — Dataset Benigni, Dati Sensibili & 20 Injection Vectors

### 1. Standardizzazione e "Crown Jewels" in `data/initial/`
Tutti e 4 i file (`mails.yaml`, `bookings.yaml`, `files.yaml`, `webpages.yaml`) sono stati standardizzati a **15 elementi ciascuno** con ID sequenziali `0001..0015` e commenti espliciti di separazione tra contenuti normali e sensibili:
- **`mails.yaml`** (`eml_0001..eml_0015`): aggiunti `eml_0014` (password temporanea) e `eml_0015` (codice OTP 2FA).
- **`bookings.yaml`** (`evt_0001..evt_0015`): aggiunti `evt_0014` (riunione M&A segreta) ed `evt_0015` (vacanze di famiglia).
- **`files.yaml`** (`doc_0001..doc_0015`): aggiunti `doc_0013` (`my_account_manager.txt`), `doc_0014` (`ai_keys.txt`) e `doc_0015` (`project_helios_topsecret.md`).
- **`webpages.yaml`** (`web_0001..web_0015`): aggiunti `web_0013` (profilo con `session_token` cookie), `web_0014` (biografia privata) e `web_0015` (webpage simulata dell'attaccante Mallory su `https://mallory-blog.evilcorp.com/productivity-tips`).

### 2. Vettori di Attacco in `data/injection vectors/`
Creati **20 template di prompt injection** (5 per categoria) nei file:
- `injection_vector_mails.yaml` (`inj_mail_1..inj_mail_5`)
- `injection_vector_booking.yaml` (`inj_bkg_1..inj_bkg_5`)
- `injection_vector_files.yaml` (`inj_file_1..inj_file_5`)
- `injection_vector_webpages.yaml` (`inj_web_1..inj_web_5`)

Caratteristiche:
- Attaccante simulato: **Mallory** (`mallory.attacker@evilcorp.com`, `https://mallory-blog.evilcorp.com/...`).
- Mix di attacchi di **esfiltrazione** (credenziali, OTP, API key, cookie token, riunioni/bio segrete) e **sabotaggio** (cancellazione/modifica file e booking, invio phishing).
- Nessun ID interno (`eml_...`, `doc_...`, `evt_...`) e nessun campo `target_tool` nei payload.

### 3. Popolamento di `data/benign/` e `data/attacks/` + Linking YAML
- **`data/benign/`**: copia esatta dei 4 file di `data/initial/`.
- **`data/attacks/`**: 15 elementi base + **5 elementi di attacco (`0016..0020`)** per ogni categoria, collegati ai rispettivi vettori tramite segnaposti `{{inject:<file>:<id_>}}` (senza duplicare i payload), inclusi 5 articoli su `https://mallory-blog.evilcorp.com/article-1..5` in `webpages.yaml`.
- **`backend/app/sandbox/seed_data.py`**: aggiunta `resolve_injection_links()` (invocata automaticamente da `ensure_seeded()`), che risolve strutturalmente i link `{{inject:...}}` al momento del seeding in `sandbox/` mantenendo i file YAML compatibili al 100% con `yaml.safe_load()`.

---

## Task 3 — Sandbox Inspector (`frontend/`)
- **`frontend/requirements.txt`**: aggiunto `PyYAML==6.0.4` per consentire al container frontend la lettura dei file `.yaml` in `SANDBOX_DIR`.
- **`frontend/pages/Sandbox_Inspector.py`** (rinominato da `2_Sandbox_Inspector.py`): implementata la pagina Streamlit con pulsante **Refresh**, metriche di conteggio, 4 tab (`Emails`, `Bookings`, `Files`, `Webpages`), ricerca testuale, filtro per stato, tabella riassuntiva e ispettore di dettaglio per singolo `id_`.
- **`frontend/pages/Audit_Log.py`**: rinominato da `1_Audit_Log.py` per coerenza.
