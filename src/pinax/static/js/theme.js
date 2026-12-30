// SPDX-License-Identifier: Apache-2.0
// The chosen theme, set before the page is drawn: each page loads this first, on its own and not as a module.
try {
  if (localStorage.getItem("pinax-theme") === "dark") document.documentElement.dataset.theme = "dark";
} catch { /* no storage: the light theme */ }
