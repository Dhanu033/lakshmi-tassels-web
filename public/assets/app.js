(() => {
  "use strict";

  const state = {
    tassels: [],
    settings: { businessName: "Lakshmi Saree Tassels", whatsappNumber: "" },
    activeCategory: "All",
    selectedTassel: null,
    isAdmin: false,
    lastWhatsappMessage: "",
  };

  // ── 1. Exact <SylvaHero /> Living Green Customization ───────────────────
  const frameContainer = document.getElementById("sylva-frame-container");
  const heroFrame = document.getElementById("sylva-hero-frame");

  function applySylvaCustomization() {
    if (!heroFrame) return;
    frameContainer?.setAttribute("data-state", "ready");
    try {
      const doc = heroFrame.contentDocument;
      if (!doc || !doc.head) return;
      let styleEl = doc.getElementById("threeui-page-customization");
      if (!styleEl) {
        styleEl = doc.createElement("style");
        styleEl.id = "threeui-page-customization";
        doc.head.appendChild(styleEl);
      }
      // Exact SYLVA_TYPOGRAPHY overrides matching Scene.tsx props
      styleEl.textContent = `
        :root {
          --ink: #ffffff !important;
          --ink-soft: rgba(255, 255, 255, 0.62) !important;
          --ink-faint: rgba(255, 255, 255, 0.44) !important;
        }
        body {
          font-family: 'Lexend', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
          font-weight: 300 !important;
        }
        .headline {
          font-family: 'Lexend', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
          font-weight: 300 !important;
          font-size: calc(63 * var(--u)) !important;
          letter-spacing: -0.006em !important;
          color: #ffffff !important;
        }
        .lede {
          font-size: calc(16.5 * var(--u)) !important;
        }
      `;
    } catch {
      // Ignore cross-origin if any
    }
  }

  heroFrame?.addEventListener("load", applySylvaCustomization);

  // ── 2. Helpers ──────────────────────────────────────────────────────────
  function formatInr(amount) {
    return "₹" + Number(amount || 0).toLocaleString("en-IN");
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  async function api(url, options = {}) {
    const res = await fetch(url, {
      credentials: "same-origin",
      ...options,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data.error || `Request failed (${res.status})`);
    }
    return data;
  }

  function openModal(id) {
    const el = document.getElementById(id);
    if (el) el.hidden = false;
  }

  function closeModal(id) {
    const el = document.getElementById(id);
    if (el) el.hidden = true;
  }

  document.querySelectorAll("[data-close-modal]").forEach((btn) => {
    btn.addEventListener("click", () => closeModal(btn.dataset.closeModal));
  });

  document.querySelectorAll(".modal-backdrop").forEach((backdrop) => {
    backdrop.addEventListener("click", (e) => {
      if (e.target === backdrop) backdrop.hidden = true;
    });
  });

  // ── 3. Public Catalog ───────────────────────────────────────────────────
  function renderOfferBanner(settings) {
    const banner = document.getElementById("offer-banner");
    const textEl = document.getElementById("offer-banner-text");
    if (!banner || !textEl) return;
    const enabled = Boolean(settings?.offerBannerEnabled);
    const text = (settings?.offerBannerText || "").trim();
    if (enabled && text) {
      textEl.textContent = text;
      banner.hidden = false;
    } else {
      banner.hidden = true;
    }
  }

  async function loadCatalog() {
    const data = await api("/api/catalog");
    state.tassels = data.tassels || [];
    state.settings = data.settings || state.settings;
    const bizEl = document.getElementById("header-business-name");
    if (bizEl && state.settings.businessName) {
      bizEl.textContent = state.settings.businessName;
    }
    const addrEl = document.getElementById("front-store-address");
    if (addrEl && state.settings.storeAddress) {
      addrEl.textContent = state.settings.storeAddress;
    }
    const waLinkEl = document.getElementById("front-whatsapp-link");
    const waNum = state.settings.whatsappNumber || "918330924219";
    const displayWa = waNum.length === 12 && waNum.startsWith("91") ? waNum.slice(2) : waNum;
    if (waLinkEl) {
      waLinkEl.href = `https://wa.me/${waNum}`;
      waLinkEl.textContent = displayWa;
    }
    const footerMeta = document.getElementById("footer-address-meta");
    if (footerMeta) {
      footerMeta.textContent = `${state.settings.storeAddress || "NANDYAL, NGO'S COLONY"} • WhatsApp: ${displayWa}`;
    }
    renderOfferBanner(state.settings);
    renderCatalog();
  }

  function renderCatalog() {
    const grid = document.getElementById("tassel-grid");
    if (!grid) return;

    const items =
      state.activeCategory === "All"
        ? state.tassels
        : state.tassels.filter((t) => t.category === state.activeCategory);

    if (!items.length) {
      grid.innerHTML = `<div class="loading-state">No saree tassels found in this category yet.</div>`;
      return;
    }

    grid.innerHTML = items
      .map(
        (item) => `
      <article class="tassel-card">
        <div class="tassel-card__media" data-zoom-id="${item.id}" role="button" tabindex="0" aria-label="Zoom ${escapeHtml(item.name)}">
          <img src="${escapeHtml(item.imageUrl)}" alt="${escapeHtml(item.name)}" loading="lazy">
          <span class="tassel-card__badge">${escapeHtml(item.category)}</span>
          <span class="zoom-chip">&#128269; Zoom</span>
        </div>
        <div class="tassel-card__body">
          <p class="tassel-card__pairing">${escapeHtml(item.sareePairing)}</p>
          <h3 class="tassel-card__title">${escapeHtml(item.name)}</h3>
          <p class="tassel-card__desc">${escapeHtml(item.description)}</p>
          <div class="tassel-card__footer">
            <div class="tassel-card__price">
              ${formatInr(item.price)}
              <span>per saree pallu</span>
            </div>
            <button type="button" class="btn-order" data-order-id="${item.id}">
              Order on WhatsApp
            </button>
          </div>
        </div>
      </article>
    `
      )
      .join("");

    grid.querySelectorAll("[data-order-id]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const id = Number(btn.dataset.orderId);
        const tassel = state.tassels.find((t) => t.id === id);
        if (tassel) openOrderModal(tassel);
      });
    });

    grid.querySelectorAll("[data-zoom-id]").forEach((media) => {
      const triggerZoom = () => {
        const id = Number(media.dataset.zoomId);
        const item = state.tassels.find((t) => t.id === id);
        if (item) openZoomModal(item);
      };
      media.addEventListener("click", triggerZoom);
      media.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          triggerZoom();
        }
      });
    });
  }

  function setCategoryFilter(category) {
    state.activeCategory = category || "All";
    document.querySelectorAll(".filter-pill").forEach((p) => {
      p.classList.toggle("is-active", (p.dataset.category || "All") === state.activeCategory);
    });
    renderCatalog();
  }

  document.getElementById("category-filters")?.addEventListener("click", (e) => {
    const pill = e.target.closest(".filter-pill");
    if (!pill) return;
    setCategoryFilter(pill.dataset.category || "All");
  });

  document.querySelectorAll("[data-nav-category]").forEach((link) => {
    link.addEventListener("click", () => {
      setCategoryFilter(link.dataset.navCategory || "All");
    });
  });

  // ── 3b. Image Zoom Lightbox ─────────────────────────────────────────────
  const zoomState = { item: null, scale: 1, tx: 0, ty: 0, dragging: false, startX: 0, startY: 0, moved: false };
  const zoomViewport = document.getElementById("zoom-viewport");
  const zoomImg = document.getElementById("zoom-img");
  const zoomLevelEl = document.getElementById("zoom-level");

  function applyZoomTransform() {
    if (!zoomImg || !zoomViewport || !zoomLevelEl) return;
    if (zoomState.scale <= 1) {
      zoomState.scale = 1;
      zoomState.tx = 0;
      zoomState.ty = 0;
    }
    zoomImg.style.transform = `translate(${zoomState.tx}px, ${zoomState.ty}px) scale(${zoomState.scale})`;
    zoomLevelEl.textContent = `${Math.round(zoomState.scale * 100)}%`;
    zoomViewport.classList.toggle("is-zoomed", zoomState.scale > 1);
  }

  function openZoomModal(item) {
    zoomState.item = item;
    zoomState.scale = 1;
    zoomState.tx = 0;
    zoomState.ty = 0;
    zoomImg.src = item.imageUrl;
    zoomImg.alt = item.name;
    document.getElementById("zoom-title").textContent = item.name;
    document.getElementById("zoom-price").textContent = formatInr(item.price);
    applyZoomTransform();
    openModal("zoom-modal");
  }

  document.getElementById("zoom-in-btn")?.addEventListener("click", () => {
    zoomState.scale = Math.min(3.5, +(zoomState.scale + 0.5).toFixed(2));
    applyZoomTransform();
  });

  document.getElementById("zoom-out-btn")?.addEventListener("click", () => {
    zoomState.scale = Math.max(1, +(zoomState.scale - 0.5).toFixed(2));
    applyZoomTransform();
  });

  document.getElementById("zoom-reset-btn")?.addEventListener("click", () => {
    zoomState.scale = 1;
    applyZoomTransform();
  });

  document.getElementById("zoom-order-btn")?.addEventListener("click", () => {
    closeModal("zoom-modal");
    if (zoomState.item) openOrderModal(zoomState.item);
  });

  document.getElementById("order-preview-zoom-btn")?.addEventListener("click", () => {
    if (state.selectedTassel) openZoomModal(state.selectedTassel);
  });

  zoomViewport?.addEventListener("pointerdown", (e) => {
    zoomState.dragging = true;
    zoomState.moved = false;
    zoomState.startX = e.clientX - zoomState.tx;
    zoomState.startY = e.clientY - zoomState.ty;
  });

  window.addEventListener("pointermove", (e) => {
    if (!zoomState.dragging || zoomState.scale <= 1) return;
    const nextX = e.clientX - zoomState.startX;
    const nextY = e.clientY - zoomState.startY;
    if (Math.abs(nextX - zoomState.tx) > 3 || Math.abs(nextY - zoomState.ty) > 3) {
      zoomState.moved = true;
    }
    zoomState.tx = nextX;
    zoomState.ty = nextY;
    applyZoomTransform();
  });

  window.addEventListener("pointerup", () => {
    if (zoomState.dragging && !zoomState.moved) {
      zoomState.scale = zoomState.scale > 1 ? 1 : 2;
      applyZoomTransform();
    }
    zoomState.dragging = false;
  });

  // ── 4. Customer WhatsApp Order Flow ─────────────────────────────────────
  const orderForm = document.getElementById("order-form");
  const custQtyInput = document.getElementById("cust-qty");

  function updateOrderTotal() {
    if (!state.selectedTassel) return;
    const qty = Math.max(1, Number(custQtyInput.value || 1));
    const total = state.selectedTassel.price * qty;
    document.getElementById("order-total-price").textContent = formatInr(total);
  }

  custQtyInput?.addEventListener("input", updateOrderTotal);

  function openOrderModal(tassel) {
    state.selectedTassel = tassel;
    document.getElementById("order-preview-img").src = tassel.imageUrl;
    document.getElementById("order-preview-category").textContent = tassel.category;
    document.getElementById("order-modal-title").textContent = tassel.name;
    document.getElementById("order-preview-pairing").textContent = tassel.sareePairing;
    document.getElementById("order-preview-price").textContent = formatInr(tassel.price);
    document.getElementById("order-error").hidden = true;
    document.getElementById("order-success-box").hidden = true;
    custQtyInput.value = "1";
    updateOrderTotal();
    openModal("order-modal");
  }

  orderForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!state.selectedTassel) return;

    const errEl = document.getElementById("order-error");
    const successEl = document.getElementById("order-success-box");
    const submitBtn = document.getElementById("submit-order-btn");
    errEl.hidden = true;
    successEl.hidden = true;

    const customerName = document.getElementById("cust-name").value.trim();
    if (!customerName) {
      errEl.textContent = "Please enter your full name before sending.";
      errEl.hidden = false;
      return;
    }

    submitBtn.disabled = true;
    submitBtn.textContent = "Preparing WhatsApp Order...";

    try {
      const res = await api("/api/orders", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          tasselId: state.selectedTassel.id,
          quantity: Number(custQtyInput.value || 1),
          customerName,
          customerPhone: document.getElementById("cust-phone").value.trim(),
          customerNotes: document.getElementById("cust-notes").value.trim(),
          origin: window.location.origin,
        }),
      });

      document.getElementById("created-order-code").textContent = res.order.orderCode;
      state.lastWhatsappMessage = res.whatsappMessage || "";
      const waLink = document.getElementById("manual-whatsapp-link");
      waLink.href = res.whatsappUrl;
      successEl.hidden = false;

      window.open(res.whatsappUrl, "_blank", "noopener");
    } catch (err) {
      errEl.textContent = err.message;
      errEl.hidden = false;
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = "Send Order on WhatsApp";
    }
  });

  document.getElementById("copy-order-btn")?.addEventListener("click", async () => {
    if (!state.lastWhatsappMessage) return;
    const btn = document.getElementById("copy-order-btn");
    try {
      await navigator.clipboard.writeText(state.lastWhatsappMessage);
      btn.textContent = "Copied!";
      setTimeout(() => { btn.textContent = "Copy Order Text"; }, 2000);
    } catch {
      btn.textContent = "Use Open WhatsApp";
    }
  });

  // ── 5. Admin Authentication & Dashboard ─────────────────────────────────
  const openAdminBtn = document.getElementById("open-admin-btn");
  const mobileAdminBtn = document.getElementById("mobile-admin-btn");
  const adminBtnLabel = document.getElementById("admin-btn-label");
  const mobileAdminLabel = document.getElementById("mobile-admin-label");
  const adminLoginView = document.getElementById("admin-login-view");
  const adminDashboardView = document.getElementById("admin-dashboard-view");
  const addTasselForm = document.getElementById("add-tassel-form");
  const toggleAddTasselBtn = document.getElementById("toggle-add-tassel-btn");

  function syncAdminLabels() {
    if (adminBtnLabel) adminBtnLabel.textContent = state.isAdmin ? "Studio" : "Admin";
    if (mobileAdminLabel) mobileAdminLabel.textContent = state.isAdmin ? "Studio" : "Login";
  }

  async function checkAdminSession() {
    try {
      const me = await api("/api/admin/me");
      state.isAdmin = Boolean(me.authenticated);
      syncAdminLabels();
    } catch {
      state.isAdmin = false;
    }
  }

  async function handleOpenAdmin() {
    await checkAdminSession();
    if (state.isAdmin) {
      showAdminDashboard();
    } else {
      adminLoginView.hidden = false;
      adminDashboardView.hidden = true;
    }
    openModal("admin-modal");
  }

  openAdminBtn?.addEventListener("click", handleOpenAdmin);
  mobileAdminBtn?.addEventListener("click", handleOpenAdmin);

  toggleAddTasselBtn?.addEventListener("click", () => {
    const collapsed = addTasselForm.classList.toggle("is-mobile-collapsed");
    toggleAddTasselBtn.textContent = collapsed ? "+ Add New Saree Tassel" : "Hide Add Form";
  });

  document.getElementById("admin-login-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const errEl = document.getElementById("admin-login-error");
    errEl.hidden = true;
    try {
      await api("/api/admin/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          username: document.getElementById("admin-username").value.trim(),
          password: document.getElementById("admin-password").value,
        }),
      });
      state.isAdmin = true;
      syncAdminLabels();
      await showAdminDashboard();
    } catch (err) {
      errEl.textContent = err.message;
      errEl.hidden = false;
    }
  });

  document.getElementById("admin-logout-btn")?.addEventListener("click", async () => {
    await api("/api/admin/logout", { method: "POST" });
    state.isAdmin = false;
    syncAdminLabels();
    adminLoginView.hidden = false;
    adminDashboardView.hidden = true;
  });

  document.querySelectorAll("[data-admin-tab]").forEach((tab) => {
    tab.addEventListener("click", () => {
      const target = tab.dataset.adminTab;
      document.querySelectorAll("[data-admin-tab]").forEach((t) => t.classList.toggle("is-active", t === tab));
      document.getElementById("panel-tassels").hidden = target !== "tassels";
      document.getElementById("panel-settings").hidden = target !== "settings";
      document.getElementById("panel-orders").hidden = target !== "orders";
    });
  });

  async function showAdminDashboard() {
    adminLoginView.hidden = true;
    adminDashboardView.hidden = false;
    if (addTasselForm && !document.getElementById("edit-tassel-id").value) {
      addTasselForm.classList.add("is-mobile-collapsed");
      if (toggleAddTasselBtn) toggleAddTasselBtn.textContent = "+ Add New Saree Tassel";
    }
    const data = await api("/api/admin/dashboard");

    document.getElementById("setting-whatsapp").value = data.settings.whatsappNumber || "";
    document.getElementById("setting-bizname").value = data.settings.businessName || "";
    document.getElementById("setting-address").value = data.settings.storeAddress || "NANDYAL, NGO'S COLONY";
    document.getElementById("setting-banner-enabled").checked = Boolean(data.settings.offerBannerEnabled);
    document.getElementById("setting-banner-text").value = data.settings.offerBannerText || "";
    document.getElementById("orders-count").textContent = String((data.orders || []).length);

    renderAdminTassels(data.tassels || []);
    renderAdminOrders(data.orders || []);
  }

  function renderAdminTassels(tassels) {
    const list = document.getElementById("admin-tassel-list");
    if (!tassels.length) {
      list.innerHTML = `<p class="form-hint">No tassels added yet.</p>`;
      return;
    }
    list.innerHTML = tassels
      .map(
        (t) => `
      <div class="admin-tassel-item">
        <img src="${escapeHtml(t.imageUrl)}" alt="${escapeHtml(t.name)}">
        <div class="admin-tassel-info">
          <strong>${escapeHtml(t.name)}</strong>
          <span>${escapeHtml(t.category)} &bull; ${formatInr(t.price)}</span>
        </div>
        <div class="admin-tassel-actions">
          <button type="button" class="btn-ghost" data-edit-tassel="${t.id}">Edit</button>
          <button type="button" class="btn-danger" data-delete-tassel="${t.id}">Delete</button>
        </div>
      </div>
    `
      )
      .join("");

    list.querySelectorAll("[data-edit-tassel]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const t = tassels.find((x) => x.id === Number(btn.dataset.editTassel));
        if (!t) return;
        addTasselForm?.classList.remove("is-mobile-collapsed");
        if (toggleAddTasselBtn) toggleAddTasselBtn.textContent = "Hide Add Form";
        document.getElementById("edit-tassel-id").value = String(t.id);
        document.getElementById("tassel-form-heading").textContent = "Edit Saree Tassel";
        document.getElementById("save-tassel-btn").textContent = "Update Tassel";
        document.getElementById("cancel-edit-btn").hidden = false;
        document.getElementById("tassel-name").value = t.name;
        document.getElementById("tassel-category").value = t.category;
        document.getElementById("tassel-price").value = String(t.price);
        document.getElementById("tassel-pairing").value = t.sareePairing;
        document.getElementById("tassel-desc").value = t.description;
        document.getElementById("tassel-image-url").value = t.imageUrl;
        document.getElementById("upload-preview-img").src = t.imageUrl;
        document.getElementById("upload-preview-wrap").hidden = false;
      });
    });

    list.querySelectorAll("[data-delete-tassel]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        if (!confirm("Delete this saree tassel design?")) return;
        await api(`/api/admin/tassels/${btn.dataset.deleteTassel}`, { method: "DELETE" });
        await Promise.all([showAdminDashboard(), loadCatalog()]);
      });
    });
  }

  function renderAdminOrders(orders) {
    const list = document.getElementById("admin-orders-list");
    if (!orders.length) {
      list.innerHTML = `<p class="form-hint">No customer orders yet.</p>`;
      return;
    }
    list.innerHTML = orders
      .map(
        (o) => `
      <div class="order-row-card">
        <div class="order-row-card__top">
          <span>${escapeHtml(o.orderCode)} &mdash; ${escapeHtml(o.customerName)}</span>
          <span>${formatInr(o.totalPrice)}</span>
        </div>
        <div class="order-row-card__meta">
          ${escapeHtml(o.tasselName)} &times; ${o.quantity}
          ${o.customerPhone ? ` &bull; <a href="tel:${escapeHtml(o.customerPhone)}" style="color:inherit;text-decoration:underline;">${escapeHtml(o.customerPhone)}</a>` : ""}
          ${o.customerNotes ? "<br>Notes: " + escapeHtml(o.customerNotes) : ""}
        </div>
      </div>
    `
      )
      .join("");
  }

  function resetTasselForm() {
    document.getElementById("add-tassel-form").reset();
    document.getElementById("edit-tassel-id").value = "";
    document.getElementById("tassel-form-heading").textContent = "Add New Saree Tassel";
    document.getElementById("save-tassel-btn").textContent = "Add Tassel Design";
    document.getElementById("cancel-edit-btn").hidden = true;
    document.getElementById("upload-preview-wrap").hidden = true;
    document.getElementById("tassel-form-error").hidden = true;
  }

  document.getElementById("cancel-edit-btn")?.addEventListener("click", resetTasselForm);

  document.getElementById("tassel-file")?.addEventListener("change", async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const errEl = document.getElementById("tassel-form-error");
    errEl.hidden = true;
    try {
      const fd = new FormData();
      fd.append("file", file);
      const res = await api("/api/admin/upload", { method: "POST", body: fd });
      document.getElementById("tassel-image-url").value = res.imageUrl;
      document.getElementById("upload-preview-img").src = res.imageUrl;
      document.getElementById("upload-preview-wrap").hidden = false;
    } catch (err) {
      errEl.textContent = err.message;
      errEl.hidden = false;
    }
  });

  document.getElementById("add-tassel-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const errEl = document.getElementById("tassel-form-error");
    errEl.hidden = true;

    const editId = document.getElementById("edit-tassel-id").value;
    const payload = {
      name: document.getElementById("tassel-name").value.trim(),
      category: document.getElementById("tassel-category").value,
      price: Number(document.getElementById("tassel-price").value),
      sareePairing: document.getElementById("tassel-pairing").value.trim(),
      description: document.getElementById("tassel-desc").value.trim(),
      imageUrl: document.getElementById("tassel-image-url").value.trim(),
    };

    try {
      if (editId) {
        await api(`/api/admin/tassels/${editId}`, {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
      } else {
        await api("/api/admin/tassels", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
      }
      resetTasselForm();
      await Promise.all([showAdminDashboard(), loadCatalog()]);
    } catch (err) {
      errEl.textContent = err.message;
      errEl.hidden = false;
    }
  });

  document.getElementById("admin-settings-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const errEl = document.getElementById("settings-error");
    const okEl = document.getElementById("settings-success");
    errEl.hidden = true;
    okEl.hidden = true;
    try {
      await api("/api/admin/settings", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          whatsappNumber: document.getElementById("setting-whatsapp").value.trim(),
          businessName: document.getElementById("setting-bizname").value.trim(),
          storeAddress: document.getElementById("setting-address").value.trim(),
          offerBannerEnabled: document.getElementById("setting-banner-enabled").checked,
          offerBannerText: document.getElementById("setting-banner-text").value.trim(),
          newPassword: document.getElementById("setting-new-password").value,
        }),
      });
      document.getElementById("setting-new-password").value = "";
      okEl.hidden = false;
      await loadCatalog();
    } catch (err) {
      errEl.textContent = err.message;
      errEl.hidden = false;
    }
  });

  // Boot
  loadCatalog();
  checkAdminSession();
})();
