import { registry } from "@web/core/registry";

registry.category("web_tour.tours").add("oski_announcement_banner", {
    url: "/odoo",
    steps: () => [
        { trigger: ".o_oski_announcement:contains('Tour banner')" },
        {
            // Content change: the web client padding follows the banner height (ResizeObserver).
            trigger: ".o_oski_announcement_stack",
            run() {
                const stack = document.querySelector(".o_oski_announcement_stack");
                const client = document.querySelector(".o_web_client");
                const before = stack.offsetHeight;
                stack.querySelector(".o_oski_announcement_body").innerHTML =
                    "<p>" + "long text ".repeat(600) + "</p>";
                document.body.dataset.oskiBefore = before;
            },
        },
        {
            trigger: ".o_oski_announcement_stack",
            async run() {
                const stack = document.querySelector(".o_oski_announcement_stack");
                const client = document.querySelector(".o_web_client");
                // ResizeObserver callbacks are asynchronous: give the offset time to follow.
                for (let i = 0; i < 40 && client.style.paddingTop !== `${stack.offsetHeight}px`; i++) {
                    await new Promise((resolve) => setTimeout(resolve, 50));
                }
                if (stack.offsetHeight <= Number(document.body.dataset.oskiBefore)) {
                    throw new Error("banner did not grow");
                }
                if (client.style.paddingTop !== `${stack.offsetHeight}px`) {
                    throw new Error(`offset ${client.style.paddingTop} != ${stack.offsetHeight}px`);
                }
            },
        },
        { trigger: ".o_oski_announcement .o_oski_announcement_close", run: "click" },
        {
            trigger: "body",
            run() {
                const keys = Object.keys(window.localStorage).filter((k) => k.startsWith("oski_announcement"));
                if (!keys.some((k) => /^oski_announcement:[^:]+:\d+:\d+:/.test(k))) {
                    throw new Error(`Unexpected dismissal keys: ${keys}`);
                }
            },
        },
        { trigger: "body:not(:has(.o_oski_announcement))" },
        // Reload: the dismissal is kept in the browser, the banner stays hidden.
        { trigger: "body", expectUnloadPage: true, run() { window.location.reload(); } },
        { trigger: ".o_navbar" },
        { trigger: "body:not(:has(.o_oski_announcement))", run: () => new Promise((resolve) => setTimeout(resolve, 1000)) },
        { trigger: "body:not(:has(.o_oski_announcement))" },
    ],
});

registry.category("web_tour.tours").add("oski_announcement_banner_absent", {
    url: "/odoo",
    steps: () => [
        { trigger: ".o_navbar" },
        { trigger: "body:not(:has(.o_oski_announcement))" },
    ],
});
