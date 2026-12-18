import { advanceTime, animationFrame, expect, test } from "@odoo/hoot";
import {
    contains,
    defineModels,
    fields,
    mockService,
    models,
    mountView,
    onRpc,
    webModels,
} from "@web/../tests/web_test_helpers";

const { ResCompany, ResPartner, ResUsers } = webModels;

class Item extends models.Model {
    _name = "oski.item";
    name = fields.Char();
    _records = [
        { id: 1, name: "Alice" },
        { id: 2, name: "Bob" },
    ];
    _views = {
        list: `<list editable="bottom"><field name="name"/></list>`,
        kanban: `<kanban><templates><t t-name="card"><field name="name"/></t></templates></kanban>`,
        search: `<search/>`,
    };
}
defineModels([Item, ResCompany, ResPartner, ResUsers]);

const ACTION_ID = 7;
const INTERVAL = 10;

/**
 * Mounts a view inside a fake window action asking for `seconds` of refresh.
 * Every data read of the model is recorded as a "web_search_read" step.
 */
async function mountRefreshed(type, seconds = INTERVAL) {
    mockService("action", {
        loadAction: async () => ({ id: ACTION_ID, oski_auto_refresh_seconds: seconds }),
    });
    onRpc("oski.item", "web_search_read", () => {
        expect.step("web_search_read");
    });
    const view = await mountView({
        type,
        resModel: "oski.item",
        config: { actionId: ACTION_ID },
    });
    expect.verifySteps(["web_search_read"]);
    return view;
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
    expect(".o_selection_box").toHaveCount(1);
    await tick();
    expect.verifySteps([]);
    expect(".o_selection_box").toHaveCount(1);
});
