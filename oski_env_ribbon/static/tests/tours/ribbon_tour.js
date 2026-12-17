import { registry } from "@web/core/registry";

registry.category("web_tour.tours").add("oski_env_ribbon_tour", {
    url: "/odoo",
    steps: () => [
        { trigger: ".o_oski_env_ribbon:contains('RECETTE')" },
        {
            trigger: ".o_oski_env_ribbon",
            run() {
                const style = getComputedStyle(document.querySelector(".o_oski_env_ribbon"));
                // #112233 / #ddeeff set by the test
                if (style.color !== "rgb(221, 238, 255)" || style.backgroundColor !== "rgb(17, 34, 51)") {
                    throw new Error(`Unexpected ribbon colors: ${style.color} / ${style.backgroundColor}`);
                }
            },
        },
    ],
});

registry.category("web_tour.tours").add("oski_env_ribbon_absent_tour", {
    url: "/odoo",
    steps: () => [
        { trigger: ".o_navbar" },
        { trigger: "body:not(:has(.o_oski_env_ribbon))" },
    ],
});

// Opt-in screenshot tour (OSKI_RIBBON_SHOTS=1): signals the test to capture the page.
registry.category("web_tour.tours").add("oski_env_ribbon_shot_tour", {
    url: "/odoo/action-base.action_res_users",
    steps: () => [
        { trigger: ".o_action_manager .o_content" },
        { trigger: ".o_oski_env_ribbon", run() { console.log("oski-shot"); } },
        {
            trigger: ".o_oski_env_ribbon",
            run: () => new Promise((resolve) => setTimeout(resolve, 1500)),
        },
    ],
});
