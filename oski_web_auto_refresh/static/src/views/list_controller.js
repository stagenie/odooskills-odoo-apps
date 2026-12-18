import { patch } from "@web/core/utils/patch";
import { ListController } from "@web/views/list/list_controller";
import { useAutoRefresh } from "./auto_refresh";

patch(ListController.prototype, {
    setup() {
        super.setup(...arguments);
        useAutoRefresh(this);
    },
});
