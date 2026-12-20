# Core AI known issues

### ODOO-28 — `res_partner.autopost_bills` during test user creation

With `account`/`event_product` already installed, creating test users during the Core AI `at_install` phase can hit the Accounting NOT NULL constraint before the full registry is ready. Run the affected test classes with `@tagged("post_install", "-at_install")`; confirm both cases execute when upgrading with `--test-tags /cdpy_core_ai`. Do not change accounting schema or production defaults to make the tests pass.
