import { advanceTime, animationFrame, Deferred, expect, test } from "@odoo/hoot";
import {
    contains,
    defineModels,
    makeServerError,
    fields,
    mockService,
    models,
    mountView,
    onRpc,
    patchWithCleanup,
    serverState,
    webModels,
} from "@web/../tests/web_test_helpers";

const { ResCompany, ResPartner, ResUsers } = webModels;

class Item extends models.Model {
    _name = "oski.item";
    name = fields.Char();
    partner_id = fields.Many2one({ relation: "res.partner" });
    _records = [
        { id: 1, name: "Alice", partner_id: serverState.partnerId },
        { id: 2, name: "Bob", partner_id: serverState.publicPartnerId },
    ];
    _views = {
        list: `<list editable="bottom"><field name="name"/></list>`,
        kanban: `<kanban on_create="quick_create"><field name="partner_id"/><templates><t t-name="card"><field name="name"/></t></templates></kanban>`,
        form: `<form><field name="name"/></form>`,
        search: `<search/>`,
    };
}
defineModels([Item, ResCompany, ResPartner, ResUsers]);

let loadHook = () => {};
const ACTION_ID = 7;
const INTERVAL = 10;

/**
 * Mounts a view inside a fake window action asking for `seconds` of refresh.
 * Every data read of the model is recorded as a "web_search_read" step.
 */
async function mountRefreshed(type, seconds = INTERVAL, extra = {}) {
    loadHook = () => {};
    mockService("action", {
        loadAction: async () => ({ id: ACTION_ID, oski_auto_refresh_seconds: seconds }),
    });
    onRpc("oski.item", "web_search_read", () => {
        expect.step("web_search_read");
        return loadHook();
    });
    onRpc("oski.item", "web_read_group", () => {
        expect.step("web_search_read");
        return loadHook();
    });
    const view = await mountView({
        type,
        resModel: "oski.item",
        config: { actionId: ACTION_ID },
        ...extra,
    });
    // a grouped kanban reads the groups, then the records of each group (18)
    expect.verifySteps(extra.groupBy ? Array(3).fill("web_search_read") : ["web_search_read"]);
    return view;
}

/** console.warn of the module becomes a "warn" step (keeps the test log clean). */
function captureWarnings() {
    patchWithCleanup(console, { warn: () => expect.step("warn") });
}

async function tick(seconds = INTERVAL) {
    await advanceTime(seconds * 1000);
    await animationFrame();
}

for (const type of ["list", "kanban"]) {
    test(`${type}: reloads on tick`, async () => {
        await mountRefreshed(type);
        await tick();
        expect.verifySteps(["web_search_read"]);
        await tick();
        expect.verifySteps(["web_search_read"]);
    });

    test(`${type}: no timer when seconds is 0`, async () => {
        await mountRefreshed(type, 0);
        await tick(600);
        expect.verifySteps([]);
    });

    test(`${type}: skips while the tab is hidden`, async () => {
        await mountRefreshed(type);
        Object.defineProperty(document, "visibilityState", {
            value: "hidden",
            configurable: true,
        });
        try {
            await tick();
            expect.verifySteps([]);
        } finally {
            delete document.visibilityState;
        }
        await tick();
        expect.verifySteps(["web_search_read"]);
    });

    test(`${type}: stops after unmount`, async () => {
        const view = await mountRefreshed(type);
        await tick();
        expect.verifySteps(["web_search_read"]);
        view.__owl__.app.destroy();
        await tick(600);
        expect.verifySteps([]);
    });
}

test("list: skips while editing", async () => {
    await mountRefreshed("list");
    await contains(".o_data_row:eq(0) .o_data_cell[name=name]").click();
    expect(".o_selected_row").toHaveCount(1);
    await tick();
    expect.verifySteps([]);
    expect(".o_selected_row").toHaveCount(1);
});

test("list: skips with selection", async () => {
    await mountRefreshed("list");
    await contains(".o_data_row:eq(0) .o_list_record_selector input").click();
    expect(".o_list_selection_box").toHaveCount(1);
    await tick();
    expect.verifySteps([]);
    expect(".o_list_selection_box").toHaveCount(1);
});

test("list: a failing load skips the next tick, then retries", async () => {
    await mountRefreshed("list");
    captureWarnings();
    loadHook = () => {
        throw new Error("offline");
    };
    await tick(); // t=10: fails, next try in 20 s
    expect.verifySteps(["web_search_read", "warn"]);
    loadHook = () => {};
    await tick(); // t=20: skipped (back off)
    expect.verifySteps([]);
    await tick(); // t=30: retried, works
    expect.verifySteps(["web_search_read"]);
    await tick(); // t=40: normal interval again
    expect.verifySteps(["web_search_read"]);
});

test("list: repeated failures double the wait", async () => {
    await mountRefreshed("list");
    captureWarnings();
    loadHook = () => {
        throw new Error("offline");
    };
    await tick(); // t=10: fails, wait 20
    expect.verifySteps(["web_search_read", "warn"]);
    await tick(20); // t=30: fails, wait 40
    expect.verifySteps(["web_search_read", "warn"]);
    await tick(30); // t=60: nothing
    expect.verifySteps([]);
    loadHook = () => {};
    await tick(10); // t=70: retried, works
    expect.verifySteps(["web_search_read"]);
    await tick(); // t=80: normal interval again
    expect.verifySteps(["web_search_read"]);
});

test("list: an expired session stops the refresh", async () => {
    await mountRefreshed("list");
    captureWarnings();
    loadHook = () => {
        throw makeServerError({ errorName: "odoo.http.SessionExpiredException" });
    };
    await tick();
    expect.verifySteps(["web_search_read", "warn"]);
    loadHook = () => {};
    await tick(600);
    expect.verifySteps([]);
});

test("list: a load that never answers does not stop the refresh", async () => {
    await mountRefreshed("list");
    captureWarnings();
    loadHook = () => new Promise(() => {});
    await tick(); // t=10: hangs
    expect.verifySteps(["web_search_read"]);
    await tick(50); // t=60: still waiting
    expect.verifySteps([]);
    loadHook = () => {};
    await tick(); // t=70: given up after 60 s, next try in 20 s
    expect.verifySteps(["warn"]);
    await tick(20); // t=90: retried
    expect.verifySteps(["web_search_read"]);
});

test("list: no second load while one is pending", async () => {
    await mountRefreshed("list");
    const pending = new Deferred();
    loadHook = () => pending;
    await tick();
    expect.verifySteps(["web_search_read"]);
    await tick();
    await tick();
    expect.verifySteps([]);
    pending.resolve();
    await animationFrame();
    loadHook = () => {};
    await tick();
    expect.verifySteps(["web_search_read"]);
});

test("kanban: skips while the quick create is open", async () => {
    await mountRefreshed("kanban", INTERVAL, { groupBy: ["partner_id"] });
    await contains(".o-kanban-button-new").click();
    await animationFrame();
    expect(".o_kanban_quick_create").toHaveCount(1);
    await tick();
    expect.verifySteps([]);
    expect(".o_kanban_quick_create").toHaveCount(1);
});

test("kanban: skips while a card is being dragged", async () => {
    await mountRefreshed("kanban", INTERVAL, { groupBy: ["partner_id"] });
    const { moveTo, drop } = await contains(".o_kanban_group:first-child .o_kanban_record").drag();
    await moveTo(".o_kanban_group:nth-child(2)");
    expect(".o_kanban_record.o_dragged").toHaveCount(1);
    await tick();
    expect.verifySteps([]);
    await drop();
});
