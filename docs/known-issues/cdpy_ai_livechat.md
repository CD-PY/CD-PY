# Known issue — cdpy_ai_livechat (ODOO-32)

## TC-LC-07 — Public-user operator partner access on a no-demo database

- **Observed:** 22 Dec 2026, combined Docker Odoo 19 / PostgreSQL 16 tests, clean default installation without DEMO. Result 48/49 passed, one failure. The HTTP request failed with `AccessError` because public user could not read `res.users` while evaluating `operator_user.partner_id` in `cdpy_ai_livechat/controllers/main.py:128`.
- **Reproduction:** Fresh disposable no-demo DB, install the four CDPY addons, run the suite with `--without-demo=all --test-enable --stop-after-init` (no real AI credentials). Inspect the Live Chat public route test.
- **Current status:** Fresh installation with explicit `--with-demo` and `CDPY_EXPECT_DEMO=1` at commit `03dbf37` passed 49/49 tests, 0 ERROR/CRITICAL. The no-demo failure was not reproduced in that different fixture environment, and must not be reported as fixed.
- **Next action:** Live Chat owner to isolate the operator selection and permitted partner access; do not grant public read access to all users. Re-run the targeted public/RBAC scenarios on a clean no-demo database before production acceptance. No runtime permissions or application code changed for this issue by ODOO-32.
- **Evidence:** [ODOO-32 final Docker log](https://chuyende-python-odoo.atlassian.net/browse/ODOO-32?focusedCommentId=10112); [initial regression and upgrade evidence](https://chuyende-python-odoo.atlassian.net/browse/ODOO-32?focusedCommentId=10111).
