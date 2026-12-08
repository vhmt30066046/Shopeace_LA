"use strict";
// Helpers shared by both pages. Text from the dataset is only ever set with
// textContent (never innerHTML), so product titles cannot inject scripts.
const $ = (id) => document.getElementById(id);

function el(tag, attributes, ...children) {
  const node = document.createElement(tag);
  for (const key in attributes || {}) {
    if (key.startsWith("on")) node.addEventListener(key.slice(2), attributes[key]);
    else if (key === "class") node.className = attributes[key];
    else if (attributes[key] !== false && attributes[key] != null) node.setAttribute(key, attributes[key]);
  }
  for (const child of children) {
    if (child != null && child !== false) node.append(child);
  }
  return node;
}

let tokenKey = "ls_token";
let token = "";
let onSignedOut = () => {};

function loadToken(key) {
  tokenKey = key;
  try { token = localStorage.getItem(key) || ""; } catch (e) { token = ""; }
}
function saveToken(value) {
  token = value;
  try { localStorage.setItem(tokenKey, value); } catch (e) { /* private mode */ }
}

async function api(method, url, body) {
  const options = { method, headers: {} };
  if (token) options.headers.Authorization = "Bearer " + token;
  if (body) options.body = JSON.stringify(body);
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok) {
    if (response.status === 401 && token) { saveToken(""); onSignedOut(); }
    throw new Error(data.error || "Request failed");
  }
  return data;
}

let toastTimer = null;
function toast(message) {
  let box = $("toast");
  if (!box) { box = el("div", { id: "toast", class: "toast", role: "status" }); }
  // an open dialog sits above the page, so the message must go inside it
  (document.querySelector("dialog[open]") || document.body).append(box);
  box.textContent = message;
  box.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { box.hidden = true; }, 3500);
}

// Run an async action and show any error to the user.
async function attempt(action) {
  try { await action(); } catch (error) { toast(error.message); }
}

function money(value, currency) {
  const code = !currency ? "VND" : currency;
  if (code === "VND" || code === "TWD") {
    return Number(value).toLocaleString("vi-VN", { maximumFractionDigits: 0 }) + " VND";
  }
  return code + " " + Number(value).toLocaleString("en-US", { maximumFractionDigits: 2 });
}
const when = (seconds) => new Date(seconds * 1000).toLocaleString();
