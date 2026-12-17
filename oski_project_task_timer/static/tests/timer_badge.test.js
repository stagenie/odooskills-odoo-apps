import { describe, expect, test } from "@odoo/hoot";
import { click } from "@odoo/hoot-dom";
import { advanceTime, animationFrame } from "@odoo/hoot-mock";
import {
    defineModels,
    fields,
    models,
    mountView,
    onRpc,
} from "@web/../tests/web_test_helpers";

import { defineMailModels } from "@mail/../tests/mail_test_helpers";
import { formatTimerSeconds } from "@oski_project_task_timer/timer_badge/timer_badge";

class OskiTimerDemo extends models.Model {
    _name = "oski.timer.demo";

    name = fields.Char();
    oski_timer_state = fields.Selection({
        selection: [
            ["running", "Running"],
            ["paused", "Paused"],
        ],
    });
    oski_timer_elapsed = fields.Integer();

    _records = [
        { id: 1, name: "Running task", oski_timer_state: "running", oski_timer_elapsed: 65 },
        { id: 2, name: "Paused task", oski_timer_state: "paused", oski_timer_elapsed: 30 },
        { id: 3, name: "Idle task", oski_timer_state: false, oski_timer_elapsed: 0 },
    ];
}

defineMailModels();
defineModels([OskiTimerDemo]);

const KANBAN_ARCH = `
    <kanban>
        <field name="oski_timer_state"/>
        <templates>
            <t t-name="card">
                <field name="name"/>
                <field name="oski_timer_elapsed" widget="oski_timer_badge" options="{'buttons': true}"/>
            </t>
        </templates>
    </kanban>`;

describe("oski_project_task_timer badge", () => {
    test("format", () => {
        expect(formatTimerSeconds(0)).toBe("00:00:00");
        expect(formatTimerSeconds(65)).toBe("00:01:05");
        expect(formatTimerSeconds(30 * 3600 + 61)).toBe("30:01:01");
    });

    test("running badge ticks, paused badge does not", async () => {
        await mountView({ type: "kanban", resModel: "oski.timer.demo", arch: KANBAN_ARCH });
        const running = ".o_kanban_record:eq(0) .o_oski_timer_badge";
        const paused = ".o_kanban_record:eq(1) .o_oski_timer_badge";
        expect(running).toHaveText("00:01:05");
        expect(running).toHaveClass("text-bg-success");
        expect(paused).toHaveText("00:00:30");

        await advanceTime(3000);
        await animationFrame();
        expect(running).toHaveText("00:01:08");
        expect(paused).toHaveText("00:00:30");

        // no timer: no badge, only the start button
        expect(".o_kanban_record:eq(2) .o_oski_timer_badge").toHaveCount(0);
        expect(".o_kanban_record:eq(2) .o_oski_timer_start").toHaveCount(1);
    });

    test("buttons call the server and reload the record", async () => {
        onRpc("oski.timer.demo", "action_oski_timer_pause", ({ args }) => {
            expect.step(`pause ${args[0]}`);
            return true;
        });
        onRpc("oski.timer.demo", "action_oski_timer_start", ({ args }) => {
            expect.step(`start ${args[0]}`);
            return true;
        });
        await mountView({ type: "kanban", resModel: "oski.timer.demo", arch: KANBAN_ARCH });
        await click(".o_kanban_record:eq(0) .o_oski_timer_pause");
        await animationFrame();
        await click(".o_kanban_record:eq(2) .o_oski_timer_start");
        await animationFrame();
        expect.verifySteps(["pause 1", "start 3"]);
        // clicking a timer button does not open the task
        expect(".o_form_view").toHaveCount(0);
    });
});
