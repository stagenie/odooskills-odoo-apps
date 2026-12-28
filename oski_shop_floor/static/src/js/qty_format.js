/** @odoo-module **/

// Quantités décimales : « 2,5 » comme « 2.5 », affichage au séparateur de la
// langue de l'utilisateur, sans zéros inutiles.
import { localization } from "@web/core/l10n/localization";

export function fmtQty(value) {
    if (value === false || value === null || value === undefined || value === "") {
        return value;
    }
    const n = Number(value);
    if (!Number.isFinite(n)) {
        return value;
    }
    return String(Number(n.toFixed(6))).replace(".", localization.decimalPoint || ".");
}

export function parseQty(text) {
    const s = String(text ?? "").replace(/\s/g, "").replace(",", ".");
    if (!/^\d*\.?\d+$|^\d+\.$/.test(s)) {
        return NaN;
    }
    return parseFloat(s);
}

export function roundQty(value, rounding) {
    const r = rounding > 0 ? rounding : 0.000001;
    const digits = Math.min(6, Math.max(0, Math.ceil(-Math.log10(r) - 1e-9)));
    return Number((Math.round(value / r) * r).toFixed(digits));
}
