from werkzeug.exceptions import Forbidden, NotFound

from odoo import http
from odoo.http import request

from ..services.g1_file_parser import G1FileValidationError, TEMPLATE_SPECS, build_g1_template


class CdpyG1TemplateController(http.Controller):
    """Authenticated download endpoints for standard G1 proposal templates."""

    @http.route(
        "/cdpy_event_workflow/g1_template/<string:fmt>",
        type="http",
        auth="user",
        methods=["GET"],
        csrf=False,
    )
    def download_g1_template(self, fmt, **kwargs):
        if not request.env.user.has_group("event.group_event_user"):
            raise Forbidden(
                "Chỉ nhân viên Ban tổ chức sự kiện (Event User) mới có quyền tải biểu mẫu G1."
            )
        fmt_clean = (fmt or "").strip().lower()
        if fmt_clean not in TEMPLATE_SPECS:
            raise NotFound("Định dạng biểu mẫu không tồn tại.")
        try:
            content, filename, mimetype = build_g1_template(fmt_clean)
        except G1FileValidationError as exc:
            raise NotFound(str(exc)) from exc

        headers = [
            ("Content-Type", mimetype),
            ("Content-Disposition", f'attachment; filename="{filename}"'),
            ("Content-Length", str(len(content))),
            ("X-Content-Type-Options", "nosniff"),
        ]
        return request.make_response(content, headers=headers)

