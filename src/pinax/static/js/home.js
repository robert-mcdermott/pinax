// SPDX-License-Identifier: Apache-2.0
// The front page: in the demo, who to look around as; otherwise the way in.
import { api, html, icon, loadIdentity, mount, renderTopbar, $ } from "/js/core.js";

mount($("#icon-owner"), icon("treemap"));
mount($("#icon-ops"), icon("server"));
await loadIdentity();
renderTopbar({ mode: "home" });

const picks = { owner: ["afujimoto", "hlindqvist", "jokafor", "cmorgan", "gwhitfield"], ops: ["pnatarajan", "dosei", "hmarsh"] };
const users = await api("demo/users").catch(() => []);
const byName = Object.fromEntries(users.map((u) => [u.username, u]));
const role = (u) => (u.is_admin ? "" : u.roles?.length ? ` (${u.roles[0].role === "division" ? `head of ${u.roles[0].division}` : u.roles[0].role})`
  : u.labs.some((l) => l.role === "pi") ? " (PI)" : " (delegate)");
const chip = (u) => html`<button class="seg" data-user="${u.username}">Continue as ${u.display_name}${role(u)}</button>`;
if (users.length) {
  mount($("#owner-personas"), picks.owner.filter((n) => byName[n]).map((n) => chip(byName[n])));
  mount($("#ops-personas"), picks.ops.filter((n) => byName[n]).map((n) => chip(byName[n])));
} else {
  // Single sign-on: no personas, just the way in.
  for (const id of ["#owner-personas", "#ops-personas"]) mount($(id), html`<a class="btn btn-primary" href="/app/">Open Pinax</a>`);
}
document.addEventListener("click", async (e) => {
  const b = e.target.closest("button.seg[data-user]");
  if (!b) return;
  await api("demo/session", { method: "POST", body: { username: b.dataset.user } });
  location.href = "/app/";
});
