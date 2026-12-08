"use strict";
let page = 1;
let pages = 1;
let mode = "register";
let cartData = null;
const FILTERS = ["q", "category", "min_price", "max_price", "min_rating", "shop_type", "shop", "sort"];

loadToken("ls_customer_token");
onSignedOut = showAuth;

function showAuth() { $("auth").hidden = false; $("app").hidden = true; }

function setMode(next) {
  mode = next;
  $("tab-register").classList.toggle("on", mode === "register");
  $("tab-login").classList.toggle("on", mode === "login");
  $("auth-submit").textContent = mode === "register" ? "Create account" : "Log in";
}
$("tab-register").onclick = () => setMode("register");
$("tab-login").onclick = () => setMode("login");

$("auth-form").onsubmit = (event) => {
  event.preventDefault();
  attempt(async () => {
    const body = { username: $("username").value, password: $("password").value };
    if (mode === "register") {
      const result = await api("POST", "/api/register", body);
      $("password").value = "";
      setMode("login");
      toast(result.message);
    } else {
      const result = await api("POST", "/api/login", body);
      saveToken(result.token);
      $("auth-form").reset();
      await start();
    }
  });
};

$("logout").onclick = () => attempt(async () => {
  await api("POST", "/api/logout");
  saveToken("");
  showAuth();
});

async function start() {
  $("auth").hidden = true;
  $("app").hidden = false;
  const data = await api("GET", "/api/categories");
  const select = $("category");
  select.replaceChildren(el("option", { value: "" }, "All categories"));
  for (const name of data.categories) select.append(el("option", { value: name }, name));
  page = 1;
  await refreshCart();
  await show("shop");
}

async function show(view) {
  for (const name of ["shop", "wishlist", "cart", "orders"]) $("view-" + name).hidden = name !== view;
  for (const button of document.querySelectorAll("[data-view]")) {
    button.classList.toggle("on", button.dataset.view === view);
  }
  if (view === "shop") { await loadHome(); await loadProducts(); }
  if (view === "wishlist" || view === "cart") await refreshCart();
  if (view === "orders") await loadOrders();
}
for (const button of document.querySelectorAll("[data-view]")) {
  button.onclick = () => attempt(() => show(button.dataset.view));
}

function picture(product) {
  const box = el("div", { class: "pic", onclick: () => openDetail(product.item_id) });
  const letter = () => box.replaceChildren(product.title.slice(0, 1));
  if (product.image) {
    box.append(el("img", { src: product.image, alt: "", loading: "lazy", referrerpolicy: "no-referrer", onerror: letter }));
  } else letter();
  return box;
}

function productCard(product, inWishlist) {
  let price = money(product.price_min, product.currency);
  if (product.price_max > product.price_min) price += " +";
  return el("article", { class: "card" },
    picture(product),
    el("div", { class: "body" },
      el("div", { class: "title", title: product.title, onclick: () => openDetail(product.item_id) }, product.title),
      el("div", { class: "price" }, price),
      el("div", { class: "muted" }, "★ " + product.rating_avg + " (" + product.rating_count + ") · ♥ " + product.liked_count),
      el("div", null,
        el("span", { class: "badge" }, product.shop_type),
        product.free_shipping && el("span", { class: "badge" }, "Free shipping")),
      el("div", { class: "muted" }, product.shop_name),
      el("div", { class: "actions" },
        el("button", { class: "primary", disabled: product.stock < 1, onclick: () => addToCart(product.item_id) },
          product.stock < 1 ? "Sold out" : "Add to cart"),
        inWishlist
          ? el("button", { class: "danger", onclick: () => cartAction("DELETE", "/api/wishlist/" + encodeURIComponent(product.item_id), null, "Removed from wishlist") }, "Remove")
          : el("button", { title: "Add to wishlist", "aria-label": "Add to wishlist", onclick: () => cartAction("POST", "/api/wishlist/" + encodeURIComponent(product.item_id), null, "Saved to wishlist") }, "♡"))));
}

function fill(container, products, emptyText, inWishlist) {
  const box = $(container);
  box.replaceChildren();
  let shown = false;
  for (const product of products) { box.append(productCard(product, inWishlist)); shown = true; }
  if (!shown) box.append(el("div", { class: "muted" }, emptyText));
}

async function loadHome() {
  const data = await api("GET", "/api/home");
  fill("recommended", data.recommended, "Nothing to suggest yet.");
  fill("best", data.best_sellers, "No best sellers yet.");
}

async function loadProducts() {
  const params = new URLSearchParams({ page });
  let filtering = false;
  for (const name of FILTERS) {
    const value = $(name).value;
    if (value) {
      params.set(name, value);
      if (name !== "sort") filtering = true;
    }
  }
  $("showcase").hidden = filtering || page > 1;
  const data = await api("GET", "/api/products?" + params);
  fill("products", data.products, "No products match these filters.");
  pages = data.pages || 1;
  $("total").textContent = "(" + data.total.toLocaleString() + ")";
  $("page-label").textContent = "Page " + page + " of " + pages;
  $("prev").disabled = page <= 1;
  $("next").disabled = page >= pages;
}

$("filters").onsubmit = (event) => { event.preventDefault(); page = 1; attempt(loadProducts); };
$("filters").onreset = () => setTimeout(() => { page = 1; attempt(loadProducts); }, 0);
$("sort").onchange = () => { page = 1; attempt(loadProducts); };
$("prev").onclick = () => { page -= 1; attempt(loadProducts); };
$("next").onclick = () => { page += 1; attempt(loadProducts); };

function drawCart(data) {
  cartData = data;
  $("cart-count").textContent = data.item_count;
  $("wish-count").textContent = data.wishlist_count;
  for (const button of document.querySelectorAll(".undo")) button.disabled = !data.can_undo;
  fill("wishlist", data.wishlist, "Your wishlist is empty.", true);

  const box = $("cart-lines");
  box.replaceChildren();
  for (const item of data.cart) {
    const url = "/api/cart/" + encodeURIComponent(item.item_id);
    box.append(el("div", { class: "row" },
      el("div", { class: "name" }, item.title, el("div", { class: "muted" }, money(item.price_min, item.currency) + " each · " + item.stock + " in stock")),
      el("input", { class: "qty", type: "number", min: 1, max: item.stock, value: item.quantity, "aria-label": "Quantity",
        onchange: (event) => cartAction("PUT", url, { quantity: Number(event.target.value) }, "Quantity updated") }),
      el("b", null, money(item.line_total, item.currency)),
      el("button", { class: "danger", onclick: () => cartAction("DELETE", url, null, "Removed from cart") }, "Remove")));
  }
  if (!data.cart_lines) box.append(el("div", { class: "muted" }, "Your cart is empty."));
  $("cart-totals").replaceChildren(
    el("div", null, "Items: " + data.item_count),
    el("div", null, "Subtotal: " + money(data.subtotal)),
    el("div", null, "Shipping: " + money(data.shipping)),
    el("b", null, "Total: " + money(data.total)));
  $("pay").disabled = !data.cart_lines;
}

async function refreshCart() { drawCart(await api("GET", "/api/cart")); }

function cartAction(method, url, body, message) {
  return attempt(async () => {
    try {
      drawCart(await api(method, url, body));
    } catch (error) {
      if (cartData) drawCart(cartData); // put the old quantity back
      throw error;
    }
    toast(message);
  });
}
const addToCart = (itemId) => cartAction("POST", "/api/cart", { item_id: itemId, quantity: 1 }, "Added to cart");

for (const button of document.querySelectorAll(".undo")) {
  button.onclick = () => attempt(async () => {
    const data = await api("POST", "/api/undo");
    drawCart(data);
    toast("Undone: " + data.undone);
  });
}

$("checkout").onsubmit = (event) => {
  event.preventDefault();
  $("pay").disabled = true;
  attempt(async () => {
    try {
      const order = await api("POST", "/api/checkout", {
        address: $("address").value,
        payment_method: $("payment").value,
        simulate_failure: $("fail").checked,
      });
      if (order.status === "PAYMENT_FAILED") {
        toast("Payment declined (simulation). Your cart was kept.");
      } else {
        $("checkout").reset();
        await show("orders");
        toast("Order #" + order.id + " placed.");
      }
    } finally {
      await refreshCart();
    }
  });
};

async function loadOrders() {
  const data = await api("GET", "/api/orders");
  const box = $("orders");
  box.replaceChildren();
  let shown = false;
  for (const order of data.orders) {
    shown = true;
    const panel = el("div", { class: "panel" },
      el("b", null, "Order #" + order.id + " "), el("span", { class: "badge" }, order.status.toLowerCase().replaceAll("_", " ")),
      el("div", { class: "muted" }, when(order.created_at) + " · " + order.payment_status + " · " + order.transaction_ref));
    for (const item of order.items) panel.append(el("div", null, item.quantity + " × " + item.title));
    panel.append(el("div", { class: "totals" }, "Total " + money(order.total)));
    const track = el("div", { class: "muted" });
    for (const step of order.history) track.append(el("div", null, when(step.created_at) + " — " + step.status + ": " + step.note));
    panel.append(track);
    if (order.status === "PENDING") {
      panel.append(el("button", { class: "danger", onclick: () => attempt(async () => {
        await api("POST", "/api/orders/" + order.id + "/cancel");
        await loadOrders();
      }) }, "Cancel order"));
    }
    box.append(panel);
  }
  if (!shown) box.append(el("div", { class: "muted" }, "No orders yet."));
}

function openDetail(itemId) {
  attempt(async () => {
    const product = await api("GET", "/api/products/" + encodeURIComponent(itemId));
    const dialog = $("detail");
    const similar = el("div", { class: "strip" });
    for (const other of product.similar) similar.append(productCard(other));
    dialog.replaceChildren(
      el("button", { onclick: () => dialog.close() }, "Close"),
      el("h2", null, product.title),
      el("div", { class: "price" }, money(product.price_min, product.currency)
        + (product.price_max > product.price_min ? " – " + money(product.price_max, product.currency) : "")),
      el("p", { class: "muted" }, [product.categories, "★ " + product.rating_avg, product.shop_name + " (" + product.shop_location + ")",
        product.stock + " in stock", product.pre_order ? "Pre-order, about " + product.estimated_days + " days" : ""].join(" · ")),
      el("div", { class: "detail" }, product.description || "No description."),
      el("div", { class: "actions" },
        el("button", { class: "primary", disabled: product.stock < 1, onclick: () => addToCart(product.item_id) }, "Add to cart"),
        el("button", { onclick: () => cartAction("POST", "/api/wishlist/" + encodeURIComponent(product.item_id), null, "Saved to wishlist") }, "♡ Wishlist")),
      el("h2", null, "Similar items"), similar);
    if (!dialog.open) dialog.showModal();
    dialog.scrollTop = 0;
  });
}

attempt(async () => {
  if (!token) { showAuth(); return; }
  await api("GET", "/api/me");
  await start();
});
