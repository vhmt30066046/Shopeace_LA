"use strict";
let page = 1;
let view = "orders";
loadToken("ls_admin_token");
onSignedOut = showAuth;

function showAuth() { $("auth").hidden = false; $("app").hidden = true; }

$("auth-form").onsubmit = (event) => {
  event.preventDefault();
  attempt(async () => {
    const result = await api("POST", "/api/admin/login", { username: $("username").value, password: $("password").value });
    saveToken(result.token);
    $("auth-form").reset();
    await show("orders");
  });
};
$("logout").onclick = () => attempt(async () => {
  await api("POST", "/api/logout");
  saveToken("");
  showAuth();
});

async function show(next) {
  view = next;
  $("auth").hidden = true;
  $("app").hidden = false;
  $("view-orders").hidden = view !== "orders";
  $("view-products").hidden = view !== "products";
  for (const button of document.querySelectorAll("[data-view]")) button.classList.toggle("on", button.dataset.view === view);
  await loadStats();
  if (view === "orders") await loadOrders();
  else await loadProducts();
}
for (const button of document.querySelectorAll("[data-view]")) button.onclick = () => attempt(() => show(button.dataset.view));

async function loadStats() {
  const s = await api("GET", "/api/admin/summary");
  const stat = (label, value) => el("div", { class: "panel" }, label, el("b", null, String(value)));
  $("stats").replaceChildren(
    stat("Products on sale", s.active + " / " + s.products), stat("Low stock (≤5)", s.low_stock),
    stat("Orders", s.orders), stat("Paid revenue", money(s.revenue)),
    stat("Waiting in queue", s.queue_size), stat("Cache hit / miss", s.cache_hits + " / " + s.cache_misses));
  $("process").disabled = !s.queue_size;
  $("process").textContent = s.next_order ? "Process next order (#" + s.next_order + ")" : "Queue is empty";
}

function act(url, message) {
  return attempt(async () => {
    await api("POST", url);
    toast(message);
    await show("orders");
  });
}
$("process").onclick = () => act("/api/admin/orders/process-next", "Order moved to processing");

async function loadOrders() {
  const data = await api("GET", "/api/admin/orders");
  const box = $("orders");
  box.replaceChildren();
  let shown = false;
  for (const order of data.orders) {
    shown = true;
    const base = "/api/admin/orders/" + order.id;
    const panel = el("div", { class: "panel" },
      el("b", null, "#" + order.id + " · " + order.username + " "),
      el("span", { class: "badge" }, order.status.toLowerCase().replaceAll("_", " ")),
      el("span", { class: "badge" }, order.verified ? "verified" : "not verified"),
      el("div", { class: "muted" }, when(order.created_at) + " · " + order.payment_method + " · " + order.payment_status + " · " + order.transaction_ref),
      el("div", { class: "muted" }, order.address));
    for (const item of order.items) {
      panel.append(el("div", null, item.quantity + " × " + item.title + " @ " + money(item.unit_price)));
    }
    panel.append(el("div", { class: "totals" }, "Subtotal " + money(order.subtotal) + " + shipping " + money(order.shipping) + " = " + money(order.total)));
    const actions = el("div", { class: "actions" });
    if (!order.verified && order.status !== "PAYMENT_FAILED") actions.append(el("button", { onclick: () => act(base + "/verify", "Transaction verified") }, "Verify transaction"));
    if (order.status === "PROCESSING") actions.append(el("button", { onclick: () => act(base + "/advance", "Marked shipped") }, "Mark shipped"));
    if (order.status === "SHIPPED") actions.append(el("button", { onclick: () => act(base + "/advance", "Marked delivered") }, "Mark delivered"));
    if (order.status === "PENDING" || order.status === "PROCESSING") actions.append(el("button", { class: "danger", onclick: () => act(base + "/cancel", "Order cancelled") }, "Cancel"));
    panel.append(actions);
    box.append(panel);
  }
  if (!shown) box.append(el("div", { class: "muted" }, "No orders yet."));
}

async function save(id, body) {
  await api("PUT", "/api/admin/products/" + encodeURIComponent(id), body);
  toast("Saved");
  await loadStats();
  await loadProducts();
}

async function loadProducts() {
  const params = new URLSearchParams({ page, q: $("q").value, sort: "price_asc" });
  const data = await api("GET", "/api/admin/products?" + params);
  const body = $("products");
  body.replaceChildren();
  for (const product of data.products) {
    const title = el("input", { class: "wide", value: product.title, "aria-label": "Title" });
    const low = el("input", { type: "number", step: "0.01", value: product.price_min, "aria-label": "Min price" });
    const high = el("input", { type: "number", step: "0.01", value: product.price_max, "aria-label": "Max price" });
    const stock = el("input", { type: "number", value: product.stock, "aria-label": "Stock" });
    body.append(el("tr", null,
      el("td", null, title, el("div", { class: "muted" }, product.item_id)),
      el("td", null, low), el("td", null, high), el("td", null, stock),
      el("td", null, product.active ? "On sale" : "Delisted"),
      el("td", null,
        el("button", { class: "primary", onclick: () => attempt(() => save(product.item_id,
          { title: title.value, price_min: Number(low.value), price_max: Number(high.value), stock: Number(stock.value) })) }, "Save"),
        " ",
        el("button", { class: product.active ? "danger" : "", onclick: () => attempt(() => save(product.item_id, { active: !product.active })) },
          product.active ? "Delist" : "Relist"))));
  }
  const pages = data.pages || 1;
  $("total").textContent = "(" + data.total.toLocaleString() + ", cheapest first)";
  $("page-label").textContent = "Page " + page + " of " + pages;
  $("prev").disabled = page <= 1;
  $("next").disabled = page >= pages;
}
$("search").onsubmit = (event) => { event.preventDefault(); page = 1; attempt(loadProducts); };
$("prev").onclick = () => { page -= 1; attempt(loadProducts); };
$("next").onclick = () => { page += 1; attempt(loadProducts); };
$("create").onsubmit = (event) => {
  event.preventDefault();
  attempt(async () => {
    const product = await api("POST", "/api/admin/products", {
      title: $("new-title").value, price: Number($("new-price").value), stock: Number($("new-stock").value),
      category: $("new-category").value, brand: $("new-brand").value,
    });
    $("create").reset();
    toast("Added " + product.item_id);
    await loadStats();
    await loadProducts();
  });
};

attempt(async () => {
  if (!token) { showAuth(); return; }
  const me = await api("GET", "/api/me");
  if (me.role !== "admin") { saveToken(""); showAuth(); return; }
  await show("orders");
});
