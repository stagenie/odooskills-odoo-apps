/** @odoo-module **/

import { Component, useState, useRef, onMounted } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { useBus } from "@web/core/utils/hooks";
import { barcodeRpc } from "./barcode_rpc";
import { ScanFeedback } from "./scan_feedback";
import { _t } from "@web/core/l10n/translation";
import { fmtQty } from "./qty_format";

export class PickingList extends Component {
    static template = "oski_stock_barcode.PickingList";
    static props = {
        pickingTypeCode: String,
        title: String,
        onPickingSelected: Function,
        onBack: Function,
    };

    setup() {
        this.fmtQty = fmtQty;
        this.notification = useService("notification");
        const barcodeService = useService("barcode");
        useBus(barcodeService.bus, "barcode_scanned", (ev) => this._onBarcodeScan(ev));

        this.state = useState({
            pickings: [],
            filter: '',
            loading: true,
        });
        this.filterRef = useRef("filterInput");

        onMounted(() => this._loadPickings());
    }

    async _loadPickings() {
        this.state.loading = true;
        try {
            this.state.pickings = await barcodeRpc('/oski_stock_barcode/get_pickings', {
                picking_type_code: this.props.pickingTypeCode,
            });
        } catch {
            this.notification.add(_t("Loading error"), { type: 'danger' });
        }
        this.state.loading = false;
    }

    get filteredPickings() {
        const q = this.state.filter.toLowerCase();
        if (!q) return this.state.pickings;
        return this.state.pickings.filter(p =>
            (p.name || '').toLowerCase().includes(q) ||
            (p.partner_name || '').toLowerCase().includes(q) ||
            (p.origin || '').toLowerCase().includes(q)
        );
    }

    _onFilterInput(ev) {
        this.state.filter = ev.target.value;
    }

    async _onBarcodeScan(ev) {
        const barcode = ev.detail.barcode;
        const result = await barcodeRpc('/oski_stock_barcode/scan_picking', {
            barcode: barcode,
            picking_type_code: this.props.pickingTypeCode,
        });
        if (result.found) {
            ScanFeedback.success();
            this.notification.add(_t("%s found", result.picking.name), { type: 'success' });
            this.props.onPickingSelected(result.picking.id);
        } else {
            ScanFeedback.error();
            this.notification.add(_t("No transfer found: %s", barcode), { type: 'warning' });
        }
    }

    _selectPicking(pickingId) {
        this.props.onPickingSelected(pickingId);
    }

    _stateLabel(state) {
        const labels = {
            'draft': _t("Draft"),
            'waiting': _t("Waiting"),
            'confirmed': _t("Waiting"),
            'assigned': _t("Ready"),
        };
        return labels[state] || state;
    }

    _stateBadgeClass(state) {
        if (state === 'assigned') return 'text-bg-success';
        if (state === 'confirmed' || state === 'waiting') return 'text-bg-warning';
        return 'text-bg-secondary';
    }

    _progressPercent(p) {
        if (!p.total_lines) return 0;
        return Math.round((p.done_lines / p.total_lines) * 100);
    }
}
