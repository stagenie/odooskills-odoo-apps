import { patch } from "@web/core/utils/patch";
import { KanbanController } from "@web/views/kanban/kanban_controller";
import { useAutoRefresh } from "./auto_refresh";

patch(KanbanController.prototype, {
    setup() {
        super.setup(...arguments);
        useAutoRefresh(this);
    },
});
