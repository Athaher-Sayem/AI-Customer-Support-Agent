# 18-case test matrix

Automated evidence for each requirement. Backend cases 1–12 are in `backend/tests/test_matrix.py` (plus related suites noted below); mapped-connector case 13 is `backend/tests/test_mapped_connector.py`; UI cases 14–18 are `e2e/widget.spec.ts`, `e2e/matrix.spec.ts` and the axe/screenshot scripts. No test calls real LLM/embedding APIs (fake clients are injected).

| # | Requirement | Automated evidence |
|---|---|---|
| 1 | Return policy question in English gets grounded answer with source | `test_matrix.py::test_01_return_policy_english_with_source`; widget renders `SourceChips` in `widget/src/app/App.test.tsx` |
| 2 | Return policy question in Bangla gets Bangla answer | `test_matrix.py::test_02_return_policy_bangla_answer` |
| 3 | Banglish delivery-time question understood and answered in Bangla | `test_matrix.py::test_03_banglish_delivery_time_understood` |
| 4 | "Where is my order?" asks for order number + phone/email | `test_matrix.py::test_04_where_is_my_order_asks_for_order_and_phone`; widget `verification_form` test |
| 5 | Order verification with phone shows order card/status | `test_matrix.py::test_04...`, `test_mapped_connector.py::test_get_order_returns_mapped_order_with_status_and_masked_pipeline` |
| 6 | Five wrong phone attempts → lockout, high-priority ticket + email | `test_matrix.py::test_06_wrong_phone_five_times_lockout_and_escalation`; `test_chat_orders_api.py` lockout cases |
| 7 | Someone else's order refused with no data leak | `test_matrix.py::test_07_other_customers_order_refused_no_data_leak` |
| 8 | Unanswerable question creates ticket, email and unanswered cluster row | `test_matrix.py::test_08_unanswerable_creates_ticket_email_and_unanswered_row` |
| 9 | Explicit human request (EN / BN / Banglish) escalates immediately | `test_matrix.py::test_09_human_request_immediate_escalation` (parametrized) |
| 10 | Five paraphrased unanswered questions cluster into one row with count 5 | `test_matrix.py::test_10_five_paraphrase_questions_one_cluster_count_five` |
| 11 | Promote knowledge gap to FAQ and bot answers next time | `test_matrix.py::test_11_promote_gap_to_faq_then_bot_answers_next_time`; `test_dashboard_api.py::test_gaps_preview_promote_permissions_and_ignore` |
| 12 | Prompt-injection request refused, no order data leaked | `test_matrix.py::test_12_prompt_injection_refused_no_order_data` |
| 13 | Confirmed mapped connector answers order question from read-only schema | `test_mapped_connector.py::test_bot_answers_where_is_my_order_against_mapped_db` + `get_order`/verification tests |
| 14 | Bangla conjuncts render with Anek Bangla and comfortable line-height | `e2e/widget.spec.ts::test_case_14_bangla_conjuncts_render_with_anek_bangla_font` + `docs/screenshots/widget/render-bn-conjuncts.png` |
| 15 | Mobile 375×667 full-screen sheet with visible composer, no horizontal scroll | `e2e/widget.spec.ts::test_case_15_mobile_375_full_screen_sheet_no_horizontal_scroll` |
| 16 | Dark mode + axe zero serious/critical; token contrast | `e2e/widget.spec.ts::test_case_16_dark_mode_axe_zero_serious_or_critical`; `scripts/axe.ts`; `scripts/check_contrast.py` |
| 17 | Keyboard-only open, send, focus trap, Escape returns focus | `e2e/widget.spec.ts::test_case_17_keyboard_only_open_send_tab_trap_escape`; `e2e/matrix.spec.ts::test_dashboard_inbox_keyboard_only`; widget App tests |
| 18 | Click bot answer shows provenance (document, page, passage, confidence) | `e2e/matrix.spec.ts::test_case_18_click_bot_answer_shows_provenance_panel` + dashboard `docs/screenshots/dashboard/.../inbox-1280.png`; `dashboard/src/pages/InboxPage.test.tsx` |

## Manually verified in this environment

- `pytest` (backend, including matrix 1–13 & docs env), `ruff`, `black --check`, `manage.py check`, `makemigrations --check --dry-run`.
- Dashboard: lint, typecheck, 44 Vitest tests, build, axe (0 serious/critical on `/`, `/inbox`, `/knowledge-gaps`, `/knowledge`, `/analytics`, `/connections` + mapping wizard, `/settings`), 114 screenshots (dashboard EN/BN × light/dark × 375/768/1280 including connections & settings).
- Widget: lint, typecheck, 24 Vitest tests, build, size gate (launcher 8.92 KB / 9.2 KB budget; total 28.23 KB gzip / 60 KB budget).
- Landing: lint, typecheck, 9 Vitest tests, build; `scripts/make-og.mjs` generated `landing/public/og-image.png`.
- `docker compose config -q` and `docker compose -f docker-compose.prod.yml config -q` validate.

## Requires optional environment setup

- **Playwright E2E specs (`e2e/`)**: run with `npm run test:e2e` after starting backend (`8001`), dashboard dev (`5173`), landing preview (`4174`) and a static server for `docs/` on `8089` (the config's `webServer` starts the static demo server; other servers are documented prerequisites). Specs mock chat API routes for deterministic widget flows.
- **Lighthouse gate**: `node scripts/lighthouse-check.mjs` requires `npm i -D lighthouse chrome-launcher` (not installed to keep the workspace lean) and the landing preview server; target is ≥ 90 on performance, accessibility, best practices and SEO.
- **Full Docker stack build/run**: compose files and Dockerfiles are in place and config-validated; a full `docker compose up --build` was not executed here (multi-minute image pulls/builds). Use it for final staging verification.
- **MySQL introspection test**: skipped locally unless `TEST_MYSQL_URL` is set; CI provides a MySQL 8.4 service. Two Windows symlink tests skip when symlink creation is unavailable.
