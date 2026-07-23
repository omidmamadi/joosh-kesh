const BASE = import.meta.env.VITE_API_BASE_URL || "/api/v1";

// ── error class ──────────────────────────────────────────────────────────────

export class ApiError extends Error {
  constructor(status, data) {
    // Normalise Django's varied error response shapes into one message:
    //   { detail: "..." }              → most DRF errors
    //   { field: ["msg"] }             → validation errors
    //   { non_field_errors: ["msg"] }  → serializer-level errors
    const msg =
      data?.detail ||
      data?.non_field_errors?.[0] ||
      Object.values(data || {})?.[0]?.[0] ||
      "خطایی رخ داده است";
    super(msg);
    this.status = status;
    this.data   = data;   // raw payload — forms use this to map field errors
  }
}

// ── csrf helper ──────────────────────────────────────────────────────────────

function getCsrf() {
  const match = document.cookie.match(/(?:^|; )csrftoken=([^;]+)/);
  return match ? match[1] : "";
}

// ── core fetch wrapper ───────────────────────────────────────────────────────

let _refreshing = null; // singleton promise — prevents concurrent refresh calls

async function request(method, path, body = null, isRetry = false) {
  const isUnsafe = !["GET", "HEAD"].includes(method);

  const res = await fetch(`${BASE}${path}`, {
    method,
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(isUnsafe && { "X-CSRFToken": getCsrf() }),
    },
    body: body ? JSON.stringify(body) : undefined,
  });

  // Token expired → try silent refresh once
  if (res.status === 401 && !isRetry) {
    if (!_refreshing) {
      _refreshing = fetch(`${BASE}/auth/refresh/`, {
        method: "POST",
        credentials: "include",
        headers: { "X-CSRFToken": getCsrf() },
      }).finally(() => { _refreshing = null; });
    }
    const refreshRes = await _refreshing;
    if (refreshRes.ok) return request(method, path, body, true);
    // Refresh failed — let 401 propagate so authStore can redirect
  }

  if (res.status === 204) return null;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(res.status, data);
  return data;
}

// multipart upload (images) — no Content-Type header: browser sets boundary
async function upload(method, path, formData) {
  const res = await fetch(`${BASE}${path}`, {
    method,
    credentials: "include",
    headers: { "X-CSRFToken": getCsrf() },
    body: formData,
  });
  if (res.status === 204) return null;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(res.status, data);
  return data;
}

const get   = (path)        => request("GET",    path);
const post  = (path, body)  => request("POST",   path, body);
const patch = (path, body)  => request("PATCH",  path, body);
const del   = (path)        => request("DELETE", path);

// ── namespaced API surface ────────────────────────────────────────────────────

export const authApi = {
  csrfInit: () => get("/auth/csrf/"),        // called on app boot to set csrftoken cookie
  me:       () => get("/auth/me/"),
  login:    (d) => post("/auth/login/",    d),
  register: (d) => post("/auth/register/", d),
  logout:   ()  => post("/auth/logout/"),
  refresh:  ()  => post("/auth/refresh/"),
};

export const menuApi = {
  getCategories: ()           => get("/menu/categories/"),
  getItems:      (p = {})     => get(`/menu/items/${_qs(p)}`),
  createCategory:(d)          => post("/menu/categories/",    d),
  updateCategory:(slug, d)    => patch(`/menu/categories/${slug}/`, d),
  deleteCategory:(slug)       => del(`/menu/categories/${slug}/`),
  createItem:    (fd)         => upload("POST",  "/menu/items/",       fd),
  updateItem:    (slug, fd)   => upload("PATCH", `/menu/items/${slug}/`, fd),
  deleteItem:    (slug)       => del(`/menu/items/${slug}/`),
  createSize:    (slug, d)    => post(`/menu/items/${slug}/sizes/`,    d),
  updateSize:    (slug, id, d)=> patch(`/menu/items/${slug}/sizes/${id}/`, d),
  deleteSize:    (slug, id)   => del(`/menu/items/${slug}/sizes/${id}/`),
};

export const cartApi = {
  get:        ()           => get("/orders/cart/"),
  addItem:    (d)          => post("/orders/cart/items/",           d),
  updateItem: (id, d)      => patch(`/orders/cart/items/${id}/`,    d),
  removeItem: (id)         => del(`/orders/cart/items/${id}/`),
  clear:      ()           => del("/orders/cart/"),
};

export const ordersApi = {
  checkout:     (d)     => post("/orders/checkout/",          d),
  list:         (p = {})=> get(`/orders/${_qs(p)}`),
  get:          (num)   => get(`/orders/${num}/`),
  updateStatus: (num, s)=> patch(`/orders/${num}/status/`, { status: s }),
};

export const paymentsApi = {
  request: (orderId) => post(`/payments/request/${orderId}/`, {}),
};

function _qs(params) {
  const s = new URLSearchParams(
    Object.fromEntries(Object.entries(params).filter(([, v]) => v != null && v !== ""))
  ).toString();
  return s ? `?${s}` : "";
}
