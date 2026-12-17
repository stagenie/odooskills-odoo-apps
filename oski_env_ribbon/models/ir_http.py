import re

from odoo import models
from odoo.tools import str2bool

DEFAULT_COLOR = "#ffffff"
DEFAULT_BACKGROUND = "#c0392b"
MAX_TEXT = 30
HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
COLOR_NAMES = {
    "white", "black", "red", "green", "blue", "orange", "yellow", "purple",
    "pink", "brown", "gray", "grey", "teal", "navy", "maroon", "olive",
    "crimson", "darkred", "darkorange", "darkgreen", "darkblue", "gold",
}


def sanitize_color(value, default):
    """Return a safe CSS color: #rgb / #rrggbb or a whitelisted name, else default."""
    value = (value or "").strip()
    if HEX_RE.match(value):
        return value.lower()
    if value.lower() in COLOR_NAMES:
        return value.lower()
    return default


class IrHttp(models.AbstractModel):
    _inherit = "ir.http"

    def _oski_env_ribbon_info(self):
        """Ribbon configuration for the current user, or None (no ribbon)."""
        if not self.env.user._is_internal():
            return None
        params = self.env["ir.config_parameter"].sudo()
        name = (params.get_param("oski_env_ribbon.name") or "").strip()[:MAX_TEXT]
        show_db = str2bool(params.get_param("oski_env_ribbon.show_db", "0"), False)
        if not (name or show_db):
            return None
        return {
            "name": name,
            "color": sanitize_color(params.get_param("oski_env_ribbon.color"), DEFAULT_COLOR),
            "background": sanitize_color(
                params.get_param("oski_env_ribbon.background"), DEFAULT_BACKGROUND),
            "show_db": show_db,
        }

    def session_info(self):
        info = super().session_info()
        ribbon = self._oski_env_ribbon_info()
        if ribbon:
            info["oski_env_ribbon"] = ribbon
        return info
