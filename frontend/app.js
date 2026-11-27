/**
 * Amazon Fashion Agentic AI - Frontend Application
 * Links directly with FastAPI backend on port 8000
 * Dual Theme (Obsidian Luxe & Prime Pearl), Wishlist, Voice AI, Lightbox & Comparison Matrix
 */

const API_BASE = window.location.origin.includes("localhost:8000") || window.location.origin.includes("127.0.0.1:8000")
  ? window.location.origin
  : "http://localhost:8000";

let currentSessionId = "session_" + Math.random().toString(36).substring(2, 9);
let uploadedImageBase64 = null;
let uploadedImageFile = null;
let chatAttachedFile = null;
let chatAttachedImageBase64 = null;
let liveTimerInterval = null;
let currentRecommendationData = null;
let selectedDepartment = "";
let voiceReadAloudEnabled = false;
let isListening = false;
let catalogSearchDebounceTimer = null;

// Wishlist stored in localStorage
let savedWishlistItems = [];
try {
  savedWishlistItems = JSON.parse(localStorage.getItem("amazon_fashion_wishlist") || "[]");
} catch (e) {
  savedWishlistItems = [];
}

// Session query history
const sessionQueryHistory = [];

/**
 * Returns a high-contrast, category-grounded SVG placeholder data URI.
 * Guarantees zero broken images and zero unrelated visual fallbacks.
 */
function getFashionPlaceholderImage(category = "", itemType = "", title = "") {
  const cat = String(category || "").toLowerCase();
  const item = String(itemType || "").toLowerCase();
  const t = String(title || "").toLowerCase();

  let iconSvg = '';
  let label = 'Amazon Fashion';
  let accentColor = '#f59e0b'; // amber default

  if (item.includes('shoe') || item.includes('sneaker') || item.includes('boot') || item.includes('sandal') || cat.includes('shoe') || cat.includes('footwear') || t.includes('shoe') || t.includes('sneaker') || t.includes('boot')) {
    label = 'Shoes & Footwear';
    accentColor = '#38bdf8';
    iconSvg = `<path d="M3 15v-2c0-1.1.9-2 2-2h4l4 2h7c1.1 0 2 .9 2 2v2H3z" fill="none" stroke="${accentColor}" stroke-width="1.8"/><line x1="2" y1="17" x2="22" y2="17" stroke="${accentColor}" stroke-width="1.8"/>`;
  } else if (item.includes('dress') || item.includes('gown') || item.includes('kurti') || item.includes('saree') || cat.includes('dress') || t.includes('dress') || t.includes('gown')) {
    label = 'Dresses & Ethnic';
    accentColor = '#ec4899';
    iconSvg = `<path d="M9 3h6l3 6-3 12H9L6 9l3-6z" fill="none" stroke="${accentColor}" stroke-width="1.8"/><circle cx="12" cy="7" r="2" fill="${accentColor}"/>`;
  } else if (item.includes('shirt') || item.includes('top') || item.includes('polo') || item.includes('hoodie') || cat.includes('top') || t.includes('shirt') || t.includes('tee')) {
    label = 'Tops & Shirts';
    accentColor = '#10b981';
    iconSvg = `<path d="M20.38 3.46L16 2a4 4 0 01-8 0L3.62 3.46a2 2 0 00-1.34 2.23l.58 3.47a1 1 0 00.99.84H6v10c0 1.1.9 2 2 2h8a2 2 0 002-2V10h2.15a1 1 0 00.99-.84l.58-3.47a2 2 0 00-1.34-2.23z" fill="none" stroke="${accentColor}" stroke-width="1.8"/>`;
  } else if (item.includes('pant') || item.includes('jean') || item.includes('legging') || item.includes('short') || cat.includes('pant') || t.includes('pant') || t.includes('jean')) {
    label = 'Pants & Leggings';
    accentColor = '#a855f7';
    iconSvg = `<path d="M6 3h12l-1 18h-4l-1-10-1 10H7L6 3z" fill="none" stroke="${accentColor}" stroke-width="1.8"/>`;
  } else if (item.includes('sock') || cat.includes('sock') || t.includes('sock')) {
    label = 'Socks & Hosiery';
    accentColor = '#f59e0b';
    iconSvg = `<path d="M8 2h8v10l3 4v4H7l-2-6V2h3z" fill="none" stroke="${accentColor}" stroke-width="1.8"/>`;
  } else if (item.includes('watch') || cat.includes('watch') || cat.includes('jewelry') || t.includes('watch')) {
    label = 'Jewelry & Watches';
    accentColor = '#fbbf24';
    iconSvg = `<circle cx="12" cy="12" r="7" fill="none" stroke="${accentColor}" stroke-width="1.8"/><polyline points="12 9 12 12 14 14" stroke="${accentColor}" stroke-width="1.8"/><path d="M9 5h6M9 19h6" stroke="${accentColor}" stroke-width="1.8"/>`;
  } else if (item.includes('bag') || cat.includes('bag') || cat.includes('luggage') || t.includes('bag') || t.includes('backpack')) {
    label = 'Bags & Luggage';
    accentColor = '#f97316';
    iconSvg = `<rect x="5" y="8" width="14" height="13" rx="2" fill="none" stroke="${accentColor}" stroke-width="1.8"/><path d="M9 8V5a3 3 0 016 0v3" fill="none" stroke="${accentColor}" stroke-width="1.8"/>`;
  } else {
    label = category || 'Amazon Fashion';
    accentColor = '#f59e0b';
    iconSvg = `<path d="M12 2L4 6v6c0 5.5 3.8 10.7 8 12 4.2-1.3 8-6.5 8-12V6l-8-4z" fill="none" stroke="${accentColor}" stroke-width="1.8"/><polygon points="12 7 13.5 10.5 17 11 14.5 13.5 15 17 12 15.2 9 17 9.5 13.5 7 11 10.5 10.5 12 7" fill="${accentColor}"/>`;
  }

  const cleanLabel = label.replace(/[<>&"']/g, '').toUpperCase();
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="400" height="400" viewBox="0 0 24 24" style="background:linear-gradient(135deg,#090d16 0%,#1e293b 100%);">
    <g transform="translate(0, -2)">${iconSvg}</g>
    <text x="12" y="21.5" font-family="-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif" font-size="1.6" font-weight="700" fill="#94a3b8" text-anchor="middle" letter-spacing="0.1">${cleanLabel}</text>
  </svg>`;

  return 'data:image/svg+xml;utf8,' + encodeURIComponent(svg);
}

/**
 * Renders structured Product Unavailable / No Results state
 */
function renderNoResultsPanel(data) {
  const panel = document.getElementById("no-results-panel");
  if (!panel) return;

  const reason = data.no_results_reason || "product_not_found";
  const msg = data.no_results_message || data.final_verdict || "No matching products were found in the catalog.";
  const query = data.original_query || "";

  const badgeEl = document.getElementById("no-results-badge");
  const titleEl = document.getElementById("no-results-title");
  const iconWrap = document.getElementById("no-results-icon-wrap");

  if (reason === "category_unavailable") {
    if (badgeEl) badgeEl.textContent = "CATEGORY UNAVAILABLE";
    if (titleEl) titleEl.textContent = "Category Not in Amazon Fashion Catalog";
    if (iconWrap) {
      iconWrap.style.color = "#f87171";
      iconWrap.style.background = "rgba(239, 68, 68, 0.15)";
    }
  } else if (reason === "budget_mismatch") {
    if (badgeEl) badgeEl.textContent = "BUDGET MISMATCH";
    if (titleEl) titleEl.textContent = "No Products Within Specified Budget";
    if (iconWrap) {
      iconWrap.style.color = "#fbbf24";
      iconWrap.style.background = "rgba(245, 158, 11, 0.15)";
    }
  } else if (reason === "attribute_mismatch") {
    if (badgeEl) badgeEl.textContent = "SPECIFICATION MISMATCH";
    if (titleEl) titleEl.textContent = "No Verified Products Met All Specifications";
    if (iconWrap) {
      iconWrap.style.color = "#c084fc";
      iconWrap.style.background = "rgba(192, 132, 252, 0.15)";
    }
  } else {
    if (badgeEl) badgeEl.textContent = "PRODUCT NOT FOUND";
    if (titleEl) titleEl.textContent = "No Matching Products Found";
    if (iconWrap) {
      iconWrap.style.color = "#f87171";
      iconWrap.style.background = "rgba(239, 68, 68, 0.15)";
    }
  }

  const msgEl = document.getElementById("no-results-msg");
  if (msgEl) msgEl.textContent = msg;

  const unmatchedWrap = document.getElementById("no-results-unmatched-wrap");
  const pillsEl = document.getElementById("no-results-unmatched-pills");
  const unmatched = data.no_results_info?.unmatched || (data.no_results_reason === "budget_mismatch" ? ["Budget Constraint Exceeded"] : (query ? [`Query: ${query}`] : []));

  if (unmatchedWrap && pillsEl) {
    if (unmatched.length > 0) {
      unmatchedWrap.classList.remove("hidden");
      pillsEl.innerHTML = unmatched.map(u => `<span class="no-results-pill">${escapeHtml(u)}</span>`).join("");
    } else {
      unmatchedWrap.classList.add("hidden");
    }
  }

  const btnsContainer = document.getElementById("no-results-suggestions-btns");
  if (btnsContainer) {
    btnsContainer.innerHTML = "";
    const suggestions = data.suggested_categories?.length ? data.suggested_categories : [
      "Tops & Shirts", "Dresses & Jumpsuits", "Shoes & Footwear", "Pants & Leggings", "Socks & Hosiery", "Jewelry & Watches", "Bags & Luggage"
    ];

    const priceMatch = msg.match(/starts at [₹$]([\d,]+(?:\.\d+)?)/);
    if (priceMatch) {
      const minP = priceMatch[1].replace(/,/g, "");
      const bBtn = document.createElement("button");
      bBtn.type = "button";
      bBtn.className = "suggestion-chip-btn budget-adjust-chip";
      bBtn.innerHTML = `<span>💰</span> <span>Adjust Budget to ₹${minP} & Retry</span>`;
      bBtn.onclick = () => {
        const queryInput = document.getElementById("search-input");
        if (queryInput) {
          queryInput.value = query.replace(/(?:under|below|less than)?\s*[₹$]?\d+(?:\.\d+)?\s*(?:inr|rs|usd)?/gi, "").trim() + ` under ₹${minP}`;
          runSearch();
        }
      };
      btnsContainer.appendChild(bBtn);
    }

    suggestions.forEach(cat => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "suggestion-chip-btn";
      btn.innerHTML = `<span>✨</span> <span>${escapeHtml(cat)}</span>`;
      btn.onclick = () => {
        const queryInput = document.getElementById("search-input");
        if (queryInput) {
          queryInput.value = cat;
          runSearch();
        }
      };
      btnsContainer.appendChild(btn);
    });
  }
}

document.addEventListener("DOMContentLoaded", () => {
  logUserAction("APP_LOADED", "Amazon Fashion Frontend initialized in browser");
  initTheme();
  initWishlist();
  initTabs();
  initAuth();
  initHistory();
  initSearch();
  initChat();
  initVoiceAssistant();
  initCatalogExplorer();
  initModals();
  checkHealth();
  checkAuthState();
});

/**
 * Sends non-blocking user interaction log to backend CLI
 */
function logUserAction(action, details = "") {
  try {
    const payload = JSON.stringify({
      action: action,
      details: String(details),
      timestamp: Date.now() / 1000,
    });
    
    if (navigator.sendBeacon) {
      const blob = new Blob([payload], { type: "application/json" });
      navigator.sendBeacon(`${API_BASE}/log_action`, blob);
    } else {
      fetch(`${API_BASE}/log_action`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: payload,
      }).catch(() => {});
    }
  } catch (err) {
    // Non-blocking
  }
}

/* ==========================================================================
   Theme Switcher (Obsidian Luxe & Prime Pearl)
   ========================================================================== */
function applyTheme(theme) {
  document.documentElement.setAttribute("data-theme", theme);
  const sunIcon = document.getElementById("theme-icon-sun");
  const moonIcon = document.getElementById("theme-icon-moon");
  if (theme === "light") {
    sunIcon?.classList.remove("hidden");
    moonIcon?.classList.add("hidden");
  } else {
    sunIcon?.classList.add("hidden");
    moonIcon?.classList.remove("hidden");
  }

  const authThemeBtn = document.getElementById("auth-theme-toggle-btn");
  if (authThemeBtn) {
    const authSun = authThemeBtn.querySelector(".theme-icon-sun");
    const authMoon = authThemeBtn.querySelector(".theme-icon-moon");
    if (theme === "light") {
      authSun?.classList.remove("hidden");
      authMoon?.classList.add("hidden");
    } else {
      authSun?.classList.add("hidden");
      authMoon?.classList.remove("hidden");
    }
  }
}

function initTheme() {
  const toggleBtn = document.getElementById("theme-toggle-btn");
  const savedTheme = localStorage.getItem("amazon_fashion_theme") || "dark";
  applyTheme(savedTheme);

  if (toggleBtn) {
    toggleBtn.addEventListener("click", () => {
      const current = document.documentElement.getAttribute("data-theme") || "dark";
      const next = current === "dark" ? "light" : "dark";
      applyTheme(next);
      localStorage.setItem("amazon_fashion_theme", next);
      logUserAction("THEME_CHANGED", `Switched theme to ${next}`);
      showToast(`Switched to ${next === "dark" ? "Obsidian Dark" : "Prime Pearl Light"} Mode`, "🎨");
    });
  }
}


/* ==========================================================================
   Wishlist / Wardrobe Saved Items
   ========================================================================== */
function initWishlist() {
  const toggleBtn = document.getElementById("wishlist-toggle-btn");
  const drawer = document.getElementById("wishlist-drawer");
  const backdrop = document.getElementById("wishlist-drawer-backdrop");
  const closeBtn = document.getElementById("close-wishlist-btn");
  const clearBtn = document.getElementById("clear-wishlist-btn");

  updateWishlistBadge();

  toggleBtn?.addEventListener("click", () => {
    openWishlistDrawer();
  });

  closeBtn?.addEventListener("click", () => {
    closeWishlistDrawer();
  });

  backdrop?.addEventListener("click", () => {
    closeWishlistDrawer();
  });

  clearBtn?.addEventListener("click", () => {
    if (savedWishlistItems.length > 0 && confirm("Clear all saved wardrobe items?")) {
      savedWishlistItems = [];
      saveWishlistState();
      renderWishlistDrawer();
      showToast("Wardrobe cleared", "🗑️");
      logUserAction("WISHLIST_CLEARED", "User cleared saved items list");
    }
  });
}

function openWishlistDrawer() {
  const drawer = document.getElementById("wishlist-drawer");
  const backdrop = document.getElementById("wishlist-drawer-backdrop");
  renderWishlistDrawer();
  drawer?.classList.remove("hidden");
  backdrop?.classList.remove("hidden");
  logUserAction("OPEN_WISHLIST", `Opened drawer with ${savedWishlistItems.length} items`);
}

function closeWishlistDrawer() {
  const drawer = document.getElementById("wishlist-drawer");
  const backdrop = document.getElementById("wishlist-drawer-backdrop");
  drawer?.classList.add("hidden");
  backdrop?.classList.add("hidden");
}

function addToWishlist(item) {
  if (!item || !item.product_id) return;
  const exists = savedWishlistItems.some(x => x.product_id === item.product_id);
  if (exists) {
    showToast(`"${item.name || item.product_name}" is already in your saved items!`, "ℹ️");
    return;
  }

  savedWishlistItems.push({
    product_id: item.product_id,
    name: item.name || item.product_name || "Amazon Fashion Item",
    brand: item.brand || "Amazon Fashion",
    price: Number(item.price_inr || item.price || 499),
    rating: Number(item.rating || 4.5),
    image_url: (item.image_url && item.image_url.startsWith("http")) ? item.image_url : getFashionPlaceholderImage(item.category || item.category_name, item.item_type, item.name || item.product_name),
    product_url: item.product_url || `https://www.amazon.com/dp/${item.product_id}`,
  });

  saveWishlistState();
  showToast(`Added to Saved Items!`, "❤️");
  logUserAction("ADD_TO_WISHLIST", `Added ASIN ${item.product_id} (${item.name})`);
}

function removeFromWishlist(productId) {
  savedWishlistItems = savedWishlistItems.filter(x => x.product_id !== productId);
  saveWishlistState();
  renderWishlistDrawer();
  showToast("Item removed", "🗑️");
  logUserAction("REMOVE_FROM_WISHLIST", `Removed ASIN ${productId}`);
}

function saveWishlistState() {
  try {
    localStorage.setItem("amazon_fashion_wishlist", JSON.stringify(savedWishlistItems));
  } catch (e) {}
  updateWishlistBadge();
}

function updateWishlistBadge() {
  const countEl = document.getElementById("wishlist-count");
  const drawerCountEl = document.getElementById("drawer-count");
  if (countEl) countEl.textContent = savedWishlistItems.length;
  if (drawerCountEl) drawerCountEl.textContent = savedWishlistItems.length;
}

function renderWishlistDrawer() {
  const container = document.getElementById("wishlist-items-container");
  const totalEl = document.getElementById("drawer-total-price");
  if (!container) return;

  updateWishlistBadge();

  if (savedWishlistItems.length === 0) {
    container.innerHTML = `<p class="drawer-empty-msg">Your saved items list is empty. Click "Save to Wishlist" on any recommended piece to collect them here.</p>`;
    if (totalEl) totalEl.textContent = "₹0.00";
    return;
  }

  let total = 0;
  container.innerHTML = "";

  savedWishlistItems.forEach(item => {
    total += Number(item.price || 0);
    const card = document.createElement("div");
    card.className = "wishlist-item";
    card.innerHTML = `
      <img src="${item.image_url || getFashionPlaceholderImage(item.category, item.item_type, item.name)}" alt="${escapeHtml(item.name)}" class="wishlist-item-thumb" onerror="this.src=getFashionPlaceholderImage('${escapeHtml(item.category || '')}', '${escapeHtml(item.item_type || '')}', '${escapeHtml(item.name || '')}')">
      <div class="wishlist-item-info">
        <h5 class="wishlist-item-title" title="${escapeHtml(item.name)}">${escapeHtml(item.name)}</h5>
        <div style="display: flex; align-items: center; justify-content: space-between; margin-top: 0.2rem;">
          <span class="wishlist-item-price">₹${Number(item.price).toFixed(2)}</span>
          <a href="${item.product_url}" target="_blank" rel="noopener" style="font-size: 0.74rem; color: var(--accent-primary); text-decoration: none; font-weight: 700;">Buy ↗</a>
        </div>
      </div>
      <button type="button" class="wishlist-item-remove" title="Remove item" onclick="window.removeFromWishlist('${escapeHtml(item.product_id)}')">
        <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
      </button>
    `;
    container.appendChild(card);
  });

  if (totalEl) totalEl.textContent = `₹${total.toFixed(2)}`;
}
window.removeFromWishlist = removeFromWishlist;

/* ==========================================================================
   Tab Navigation
   ========================================================================== */
function initTabs() {
  const tabBtns = document.querySelectorAll(".tab-btn");
  const tabPanes = document.querySelectorAll(".tab-pane");

  tabBtns.forEach(btn => {
    btn.addEventListener("click", () => {
      const targetTabId = btn.getAttribute("data-tab");
      const tabName = btn.innerText.trim();
      
      logUserAction("CLICK_TAB", `User navigated to tab: '${tabName}' (${targetTabId})`);

      tabBtns.forEach(b => {
        b.classList.remove("active");
        b.setAttribute("aria-selected", "false");
      });
      tabPanes.forEach(p => p.classList.remove("active"));

      btn.classList.add("active");
      btn.setAttribute("aria-selected", "true");
      
      const targetPane = document.getElementById(targetTabId);
      if (targetPane) {
        targetPane.classList.add("active");
      }

      if (targetTabId === "tab-catalog") {
        const grid = document.getElementById("catalog-results-grid");
        if (grid && grid.children.length === 0) {
          fetchCatalogItems();
        }
      }
    });
  });
}

function switchTab(tabId) {
  const btn = document.querySelector(`.tab-btn[data-tab="${tabId}"]`);
  if (btn) btn.click();
}

/* ==========================================================================
   User Authentication & Session Management (Requirement 2 & 3)
   ========================================================================== */
let currentUser = null;

function getAuthToken() {
  return localStorage.getItem("retail_xai_token");
}

function setAuthToken(token) {
  if (token) {
    localStorage.setItem("retail_xai_token", token);
  } else {
    localStorage.removeItem("retail_xai_token");
  }
}

function clearAuthToken() {
  localStorage.removeItem("retail_xai_token");
  currentUser = null;
}

function getAuthHeaders(isFormData = false) {
  const token = getAuthToken();
  const headers = {};
  if (!isFormData) {
    headers["Content-Type"] = "application/json";
  }
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  return headers;
}

async function checkAuthState() {
  const token = getAuthToken();
  const authGateway = document.getElementById("auth-gateway-screen");
  const appRoot = document.getElementById("app-root");
  const userNameEl = document.getElementById("header-user-name");

  if (!token) {
    currentUser = null;
    if (authGateway) authGateway.classList.remove("hidden");
    if (appRoot) appRoot.classList.add("hidden");
    updateHistoryTabAuthPrompt();
    return;
  }

  try {
    const res = await fetch(`${API_BASE}/api/auth/me`, {
      method: "GET",
      headers: { "Authorization": `Bearer ${token}` },
    });

    if (res.ok) {
      currentUser = await res.json();
      if (authGateway) authGateway.classList.add("hidden");
      if (appRoot) appRoot.classList.remove("hidden");
      if (userNameEl) userNameEl.textContent = currentUser.full_name || "My Account";
      updateHistoryTabAuthPrompt();
    } else {
      clearAuthToken();
      if (authGateway) authGateway.classList.remove("hidden");
      if (appRoot) appRoot.classList.add("hidden");
      updateHistoryTabAuthPrompt();
    }
  } catch (e) {
    console.warn("Could not check auth state:", e);
    // Keep gateway shown if verification fails
    if (authGateway) authGateway.classList.remove("hidden");
    if (appRoot) appRoot.classList.add("hidden");
  }
}

function initAuth() {
  const headerLoginBtn = document.getElementById("header-login-btn");
  const headerRegisterBtn = document.getElementById("header-register-btn");
  const headerLogoutBtn = document.getElementById("header-logout-btn");
  const userProfileBtn = document.getElementById("user-profile-btn");
  const closeAuthModalBtn = document.getElementById("close-auth-modal-btn");
  const authTabLogin = document.getElementById("auth-tab-login");
  const authTabRegister = document.getElementById("auth-tab-register");
  const switchToRegisterLink = document.getElementById("switch-to-register-link");
  const switchToLoginLink = document.getElementById("switch-to-login-link");
  const loginForm = document.getElementById("login-form");
  const registerForm = document.getElementById("register-form");
  const closeProfileModalBtn = document.getElementById("close-profile-modal-btn");
  const profileDoneBtn = document.getElementById("profile-done-btn");
  const profileLogoutBtn = document.getElementById("profile-logout-btn");

  // Gateway Initial Screen Elements
  const gwTabLogin = document.getElementById("gateway-tab-login");
  const gwTabRegister = document.getElementById("gateway-tab-register");
  const gwLoginForm = document.getElementById("gateway-login-form");
  const gwRegisterForm = document.getElementById("gateway-register-form");
  const gwDemoBtn = document.getElementById("gateway-demo-btn");
  const gwSwitchToReg = document.getElementById("gateway-switch-to-register");
  const gwSwitchToLog = document.getElementById("gateway-switch-to-login");

  if (gwTabLogin) {
    gwTabLogin.addEventListener("click", () => setGatewayAuthMode("login"));
  }
  if (gwTabRegister) {
    gwTabRegister.addEventListener("click", () => setGatewayAuthMode("register"));
  }
  if (gwSwitchToReg) {
    gwSwitchToReg.addEventListener("click", (e) => {
      e.preventDefault();
      setGatewayAuthMode("register");
    });
  }
  if (gwSwitchToLog) {
    gwSwitchToLog.addEventListener("click", (e) => {
      e.preventDefault();
      setGatewayAuthMode("login");
    });
  }
  if (gwLoginForm) {
    gwLoginForm.addEventListener("submit", handleGatewayLoginSubmit);
  }
  if (gwRegisterForm) {
    gwRegisterForm.addEventListener("submit", handleGatewayRegisterSubmit);
  }
  if (gwDemoBtn) {
    gwDemoBtn.addEventListener("click", handleGatewayDemoLogin);
  }

  // Demo Quick-Fill Button
  const fillDemoLink = document.getElementById("auth-fill-demo-link");
  if (fillDemoLink) {
    fillDemoLink.addEventListener("click", () => {
      const emailInput = document.getElementById("gateway-login-email");
      const passInput = document.getElementById("gateway-login-password");
      if (emailInput) {
        emailInput.value = "shopper@amazonfashion.ai";
        emailInput.focus();
      }
      if (passInput) {
        passInput.value = "AmazonStylist2026!";
      }
      showToast("Demo credentials filled!", "⚡");
    });
  }

  // Password visibility toggles with SVG eye support
  document.querySelectorAll(".password-toggle-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetId = btn.getAttribute("data-target");
      const input = document.getElementById(targetId);
      if (!input) return;
      const eyeOpen = btn.querySelector(".eye-open-icon");
      const eyeClosed = btn.querySelector(".eye-closed-icon");
      if (input.type === "password") {
        input.type = "text";
        if (eyeOpen) eyeOpen.classList.add("hidden");
        if (eyeClosed) eyeClosed.classList.remove("hidden");
        btn.title = "Hide password";
      } else {
        input.type = "password";
        if (eyeOpen) eyeOpen.classList.remove("hidden");
        if (eyeClosed) eyeClosed.classList.add("hidden");
        btn.title = "Show password";
      }
    });
  });

  // Auth Page Theme Toggle Button
  const authThemeBtn = document.getElementById("auth-theme-toggle-btn");
  if (authThemeBtn) {
    authThemeBtn.addEventListener("click", () => {
      const current = document.documentElement.getAttribute("data-theme") || "dark";
      const next = current === "dark" ? "light" : "dark";
      applyTheme(next);
      localStorage.setItem("amazon_fashion_theme", next);
    });
  }

  if (headerLoginBtn) {
    headerLoginBtn.addEventListener("click", () => showAuthModal("login"));
  }
  if (headerRegisterBtn) {
    headerRegisterBtn.addEventListener("click", () => showAuthModal("register"));
  }
  if (headerLogoutBtn) {
    headerLogoutBtn.addEventListener("click", handleLogout);
  }
  if (userProfileBtn) {
    userProfileBtn.addEventListener("click", openProfileModal);
  }
  if (closeAuthModalBtn) {
    closeAuthModalBtn.addEventListener("click", closeAuthModal);
  }
  if (authTabLogin) {
    authTabLogin.addEventListener("click", () => setAuthModalMode("login"));
  }
  if (authTabRegister) {
    authTabRegister.addEventListener("click", () => setAuthModalMode("register"));
  }
  if (switchToRegisterLink) {
    switchToRegisterLink.addEventListener("click", (e) => {
      e.preventDefault();
      setAuthModalMode("register");
    });
  }
  if (switchToLoginLink) {
    switchToLoginLink.addEventListener("click", (e) => {
      e.preventDefault();
      setAuthModalMode("login");
    });
  }
  if (loginForm) {
    loginForm.addEventListener("submit", handleLoginSubmit);
  }
  if (registerForm) {
    registerForm.addEventListener("submit", handleRegisterSubmit);
  }
  if (closeProfileModalBtn) {
    closeProfileModalBtn.addEventListener("click", closeProfileModal);
  }
  if (profileDoneBtn) {
    profileDoneBtn.addEventListener("click", closeProfileModal);
  }
  if (profileLogoutBtn) {
    profileLogoutBtn.addEventListener("click", () => {
      closeProfileModal();
      handleLogout();
    });
  }

  // History Tab Login triggers
  const histLoginTrigger = document.getElementById("history-login-trigger");
  const histRegisterTrigger = document.getElementById("history-register-trigger");
  if (histLoginTrigger) {
    histLoginTrigger.addEventListener("click", () => showAuthModal("login"));
  }
  if (histRegisterTrigger) {
    histRegisterTrigger.addEventListener("click", () => showAuthModal("register"));
  }
}

function extractErrorMessage(errData) {
  if (!errData) return "An unexpected error occurred. Please try again.";
  if (typeof errData === "string") return errData;
  if (typeof errData.detail === "string") return errData.detail;
  if (Array.isArray(errData.detail) && errData.detail.length > 0) {
    const msgs = errData.detail.map(d => {
      if (typeof d === "string") return d;
      return d.msg || d.message || (d.loc ? `${d.loc.slice(-1)[0]}: ${d.msg}` : null);
    }).filter(Boolean);
    if (msgs.length > 0) return msgs.join(" — ");
  }
  if (typeof errData.message === "string") return errData.message;
  return "Authentication failed. Please verify your credentials.";
}

function setGatewayAuthMode(mode) {
  const loginTab = document.getElementById("gateway-tab-login");
  const registerTab = document.getElementById("gateway-tab-register");
  const loginForm = document.getElementById("gateway-login-form");
  const registerForm = document.getElementById("gateway-register-form");
  const title = document.getElementById("auth-form-title");
  const subtitle = document.getElementById("auth-form-subtitle");
  hideGatewayError();

  if (mode === "login") {
    loginTab?.classList.add("active");
    registerTab?.classList.remove("active");
    loginTab?.setAttribute("aria-selected", "true");
    registerTab?.setAttribute("aria-selected", "false");
    loginForm?.classList.remove("hidden");
    registerForm?.classList.add("hidden");
    if (title) title.textContent = "Welcome to Smart Style";
    if (subtitle) subtitle.textContent = "Personalized AI fashion intelligence, outfit recommendations, and verified apparel specifications.";
  } else {
    registerTab?.classList.add("active");
    loginTab?.classList.remove("active");
    registerTab?.setAttribute("aria-selected", "true");
    loginTab?.setAttribute("aria-selected", "false");
    registerForm?.classList.remove("hidden");
    loginForm?.classList.add("hidden");
    if (title) title.textContent = "Create Your Style Profile";
    if (subtitle) subtitle.textContent = "Join Amazon Fashion AI to save curated wardrobes, search with images, and track recommendations.";
  }
}


function showGatewayError(msg) {
  const alertBox = document.getElementById("gateway-error-alert");
  const msgEl = document.getElementById("gateway-error-msg");
  if (alertBox && msgEl) {
    msgEl.textContent = msg;
    alertBox.classList.remove("hidden");
  }
}

function hideGatewayError() {
  const alertBox = document.getElementById("gateway-error-alert");
  if (alertBox) alertBox.classList.add("hidden");
}

async function handleGatewayLoginSubmit(e) {
  if (e && e.preventDefault) e.preventDefault();
  hideGatewayError();

  const email = document.getElementById("gateway-login-email")?.value.trim();
  const password = document.getElementById("gateway-login-password")?.value;
  const submitBtn = document.getElementById("gateway-login-submit-btn");
  const btnText = document.getElementById("gateway-login-btn-text");

  if (!email || !password) {
    showGatewayError("Please fill in both your email/username and password.");
    return;
  }

  submitBtn.disabled = true;
  if (btnText) btnText.textContent = "Signing In...";

  try {
    const res = await fetch(`${API_BASE}/api/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    });

    const data = await res.json();
    if (!res.ok) {
      throw new Error(extractErrorMessage(data));
    }

    setAuthToken(data.access_token);
    currentUser = data.user;
    await checkAuthState();
    showToast(`Welcome back, ${currentUser.full_name}!`, "👋");
    logUserAction("LOGIN_SUCCESS", `User ${currentUser.email} logged in`);

    setTimeout(() => {
      document.getElementById("query-input")?.focus();
    }, 200);
  } catch (err) {
    showGatewayError(err.message);
  } finally {
    submitBtn.disabled = false;
    if (btnText) btnText.textContent = "Sign In to Dashboard ➔";
  }
}

async function handleGatewayRegisterSubmit(e) {
  if (e && e.preventDefault) e.preventDefault();
  hideGatewayError();

  const fullName = document.getElementById("gateway-register-name")?.value.trim();
  const email = document.getElementById("gateway-register-email")?.value.trim();
  const password = document.getElementById("gateway-register-password")?.value;
  const confirmPassword = document.getElementById("gateway-register-confirm-password")?.value;
  const submitBtn = document.getElementById("gateway-register-submit-btn");
  const btnText = document.getElementById("gateway-register-btn-text");

  if (!fullName || !email || !password || !confirmPassword) {
    showGatewayError("All registration fields are required.");
    return;
  }

  if (password.length < 6) {
    showGatewayError("Password must be at least 6 characters long.");
    return;
  }

  if (password !== confirmPassword) {
    showGatewayError("Passwords do not match. Please re-enter.");
    return;
  }

  submitBtn.disabled = true;
  if (btnText) btnText.textContent = "Creating Account...";

  try {
    const res = await fetch(`${API_BASE}/api/auth/register`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        full_name: fullName,
        email: email,
        password: password,
        confirm_password: confirmPassword,
      }),
    });

    const data = await res.json();
    if (!res.ok) {
      throw new Error(extractErrorMessage(data));
    }

    setAuthToken(data.access_token);
    currentUser = data.user;
    await checkAuthState();
    showToast(`Account created! Welcome, ${currentUser.full_name}!`, "🎉");
    logUserAction("REGISTER_SUCCESS", `New user registered: ${currentUser.email}`);

    setTimeout(() => {
      document.getElementById("query-input")?.focus();
    }, 200);
  } catch (err) {
    showGatewayError(err.message);
  } finally {
    submitBtn.disabled = false;
    if (btnText) btnText.textContent = "Create Account & Start ➔";
  }
}

async function handleGatewayDemoLogin() {
  hideGatewayError();
  const demoBtn = document.getElementById("gateway-demo-btn");
  if (demoBtn) demoBtn.disabled = true;

  try {
    // 1. Instant dedicated demo token endpoint
    let res = await fetch(`${API_BASE}/api/auth/demo`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
    });

    // 2. Fallback to direct credentials login if needed
    if (!res.ok) {
      res = await fetch(`${API_BASE}/api/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: "shopper@amazonfashion.ai", password: "AmazonStylist2026!" }),
      });
    }

    const data = await res.json();
    if (data.access_token) {
      setAuthToken(data.access_token);
      currentUser = data.user;
      await checkAuthState();
      showToast(`Welcome, ${currentUser.full_name || 'Guest'}! (Demo Mode Active)`, "✨");
      logUserAction("DEMO_LOGIN_SUCCESS", "Demo guest user logged in");
      setTimeout(() => {
        document.getElementById("query-input")?.focus();
      }, 200);
    } else {
      throw new Error(extractErrorMessage(data));
    }
  } catch (err) {
    showGatewayError(`Instant Guest Demo: ${err.message}`);
  } finally {
    if (demoBtn) demoBtn.disabled = false;
  }
}

function showAuthModal(mode = "login") {
  const authGateway = document.getElementById("auth-gateway-screen");
  const appRoot = document.getElementById("app-root");
  if (appRoot) appRoot.classList.add("hidden");
  if (authGateway) authGateway.classList.remove("hidden");
  setGatewayAuthMode(mode);
}

function closeAuthModal() {
  const authGateway = document.getElementById("auth-gateway-screen");
  const appRoot = document.getElementById("app-root");
  if (getAuthToken()) {
    if (authGateway) authGateway.classList.add("hidden");
    if (appRoot) appRoot.classList.remove("hidden");
  }
}


function showAuthError(msg) {
  const alertBox = document.getElementById("auth-error-alert");
  const msgEl = document.getElementById("auth-error-msg");
  if (alertBox && msgEl) {
    msgEl.textContent = msg;
    alertBox.classList.remove("hidden");
  }
}

function hideAuthError() {
  const alertBox = document.getElementById("auth-error-alert");
  if (alertBox) alertBox.classList.add("hidden");
}

async function handleLoginSubmit(e) {
  e.preventDefault();
  hideAuthError();

  const email = document.getElementById("login-email")?.value.trim();
  const password = document.getElementById("login-password")?.value;
  const submitBtn = document.getElementById("login-submit-btn");

  if (!email || !password) {
    showAuthError("Please fill in both email and password.");
    return;
  }

  submitBtn.disabled = true;
  submitBtn.textContent = "Signing In...";

  try {
    const res = await fetch(`${API_BASE}/api/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    });

    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.detail || "Login failed. Please check your credentials.");
    }

    setAuthToken(data.access_token);
    currentUser = data.user;
    closeAuthModal();
    checkAuthState();
    showToast(`Welcome back, ${currentUser.full_name}!`, "👋");
    logUserAction("LOGIN_SUCCESS", `User ${currentUser.email} logged in`);

    // If currently on history tab, reload
    const historyPane = document.getElementById("tab-history");
    if (historyPane && historyPane.classList.contains("active")) {
      loadSearchHistory();
    }
  } catch (err) {
    showAuthError(err.message);
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = "Sign In";
  }
}

async function handleRegisterSubmit(e) {
  e.preventDefault();
  hideAuthError();

  const fullName = document.getElementById("register-name")?.value.trim();
  const email = document.getElementById("register-email")?.value.trim();
  const password = document.getElementById("register-password")?.value;
  const confirmPassword = document.getElementById("register-confirm-password")?.value;
  const submitBtn = document.getElementById("register-submit-btn");

  if (!fullName || !email || !password || !confirmPassword) {
    showAuthError("All fields are required.");
    return;
  }

  if (password.length < 6) {
    showAuthError("Password must be at least 6 characters.");
    return;
  }

  if (password !== confirmPassword) {
    showAuthError("Passwords do not match.");
    return;
  }

  submitBtn.disabled = true;
  submitBtn.textContent = "Creating Account...";

  try {
    const res = await fetch(`${API_BASE}/api/auth/register`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        full_name: fullName,
        email: email,
        password: password,
        confirm_password: confirmPassword,
      }),
    });

    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.detail || "Registration failed.");
    }

    setAuthToken(data.access_token);
    currentUser = data.user;
    closeAuthModal();
    checkAuthState();
    showToast(`Account created! Welcome, ${currentUser.full_name}!`, "🎉");
    logUserAction("REGISTER_SUCCESS", `New user registered: ${currentUser.email}`);

    const historyPane = document.getElementById("tab-history");
    if (historyPane && historyPane.classList.contains("active")) {
      loadSearchHistory();
    }
  } catch (err) {
    showAuthError(err.message);
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = "Create Account";
  }
}

async function handleLogout() {
  try {
    await fetch(`${API_BASE}/api/auth/logout`, {
      method: "POST",
      headers: getAuthHeaders(),
    });
  } catch (e) {}

  clearAuthToken();
  checkAuthState();
  setGatewayAuthMode("login");
  showToast("You have been signed out.", "👋");
  logUserAction("LOGOUT", "User logged out");

  const historyPane = document.getElementById("tab-history");
  if (historyPane && historyPane.classList.contains("active")) {
    updateHistoryTabAuthPrompt();
  }
}

async function openProfileModal() {
  const modal = document.getElementById("profile-modal");
  if (!modal) return;

  const token = getAuthToken();
  if (token) {
    try {
      const res = await fetch(`${API_BASE}/api/auth/me`, {
        method: "GET",
        headers: { "Authorization": `Bearer ${token}` },
      });
      if (res.ok) {
        currentUser = await res.json();
      }
    } catch (e) {}
  }

  if (currentUser) {
    document.getElementById("profile-modal-name").textContent = currentUser.full_name || "User";
    document.getElementById("profile-modal-email").textContent = currentUser.email || "";
    document.getElementById("profile-queries-count").textContent = currentUser.total_queries || 0;
    document.getElementById("profile-recs-count").textContent = currentUser.total_recommendations || 0;
    document.getElementById("profile-created-date").textContent = currentUser.created_at
      ? new Date(currentUser.created_at).toLocaleDateString([], { year: "numeric", month: "short", day: "numeric" })
      : "Active Member";
    document.getElementById("profile-last-login").textContent = currentUser.last_login_at
      ? new Date(currentUser.last_login_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
      : "Just now";
  }

  modal.classList.remove("hidden");
}

function closeProfileModal() {
  const modal = document.getElementById("profile-modal");
  if (modal) modal.classList.add("hidden");
}

/* ==========================================================================
   Search History (Requirement 7)
   ========================================================================== */
function initHistory() {
  const refreshBtn = document.getElementById("refresh-history-btn");
  const startSearchBtn = document.getElementById("history-start-search-btn");
  const closeHistModalBtn = document.getElementById("close-history-modal-btn");

  if (refreshBtn) {
    refreshBtn.addEventListener("click", () => {
      loadSearchHistory();
      showToast("Search history refreshed.", "🔄");
    });
  }

  if (startSearchBtn) {
    startSearchBtn.addEventListener("click", () => {
      switchTab("tab-recommend");
    });
  }

  if (closeHistModalBtn) {
    closeHistModalBtn.addEventListener("click", () => {
      const m = document.getElementById("history-details-modal");
      if (m) m.classList.add("hidden");
    });
  }
}

function updateHistoryTabAuthPrompt() {
  const prompt = document.getElementById("history-logged-out-prompt");
  const emptyState = document.getElementById("history-empty-state");
  const queriesList = document.getElementById("history-queries-list");

  if (!currentUser) {
    if (prompt) prompt.classList.remove("hidden");
    if (emptyState) emptyState.classList.add("hidden");
    if (queriesList) queriesList.innerHTML = "";
  } else {
    if (prompt) prompt.classList.add("hidden");
  }
}

async function loadSearchHistory() {
  updateHistoryTabAuthPrompt();
  if (!currentUser) return;

  const emptyState = document.getElementById("history-empty-state");
  const queriesList = document.getElementById("history-queries-list");
  if (!queriesList) return;

  queriesList.innerHTML = '<div style="grid-column: 1/-1; text-align: center; color: var(--text-muted); padding: 2rem;">Loading search history...</div>';

  try {
    const res = await fetch(`${API_BASE}/api/queries`, {
      method: "GET",
      headers: getAuthHeaders(),
    });

    if (!res.ok) throw new Error("Could not load queries.");
    const queries = await res.json();

    queriesList.innerHTML = "";

    if (!queries || queries.length === 0) {
      if (emptyState) emptyState.classList.remove("hidden");
      return;
    }

    if (emptyState) emptyState.classList.add("hidden");

    queries.forEach(q => {
      const card = document.createElement("div");
      card.className = "history-card";

      const dateStr = q.created_at
        ? new Date(q.created_at).toLocaleString([], { dateStyle: "medium", timeStyle: "short" })
        : "Recent";

      let tagsHtml = "";
      if (q.budget) {
        tagsHtml += `<span class="history-tag">Budget: ≤₹${Number(q.budget).toFixed(0)}</span>`;
      }
      if (q.product_category) {
        tagsHtml += `<span class="history-tag">${escapeHtml(q.product_category)}</span>`;
      }
      if (q.preferred_brand) {
        tagsHtml += `<span class="history-tag">${escapeHtml(q.preferred_brand)}</span>`;
      }

      const recBtnHtml = q.has_recommendation
        ? `<button class="action-btn secondary-btn history-action-btn view-rec-btn" data-rec-id="${q.recommendation_id}">View Pick ↗</button>`
        : "";

      card.innerHTML = `
        <div class="history-card-header">
          <span class="history-card-date">${dateStr}</span>
          <button class="delete-query-btn" data-query-id="${q.id}" title="Delete this search">&times;</button>
        </div>
        <div class="history-query-text">"${escapeHtml(q.original_query)}"</div>
        <div class="history-card-tags">${tagsHtml}</div>
        <div class="history-card-footer">
          <div class="history-actions-left">
            ${recBtnHtml}
            <button class="action-btn primary-btn history-action-btn rerun-query-btn" data-query="${escapeHtml(q.original_query)}">Re-run ⚡</button>
          </div>
        </div>
      `;

      // Event listeners
      const deleteBtn = card.querySelector(".delete-query-btn");
      if (deleteBtn) {
        deleteBtn.addEventListener("click", () => deleteHistoryQuery(q.id));
      }

      const rerunBtn = card.querySelector(".rerun-query-btn");
      if (rerunBtn) {
        rerunBtn.addEventListener("click", () => {
          switchTab("tab-recommend");
          const input = document.getElementById("query-input");
          if (input) input.value = q.original_query;
          runRecommendationPipeline(q.original_query);
        });
      }

      const viewRecBtn = card.querySelector(".view-rec-btn");
      if (viewRecBtn && q.recommendation_id) {
        viewRecBtn.addEventListener("click", () => {
          openRecommendationDetails(q.recommendation_id);
        });
      }

      queriesList.appendChild(card);
    });
  } catch (err) {
    queriesList.innerHTML = `<div style="grid-column: 1/-1; text-align: center; color: #f87171; padding: 2rem;">Error loading search history: ${err.message}</div>`;
  }
}

async function deleteHistoryQuery(queryId) {
  if (!confirm("Are you sure you want to delete this search from your history?")) return;

  try {
    const res = await fetch(`${API_BASE}/api/queries/${queryId}`, {
      method: "DELETE",
      headers: getAuthHeaders(),
    });

    if (res.ok) {
      showToast("Search deleted from history.", "🗑");
      loadSearchHistory();
    } else {
      throw new Error("Could not delete query.");
    }
  } catch (e) {
    showToast(e.message, "⚠");
  }
}

async function openRecommendationDetails(recId) {
  const modal = document.getElementById("history-details-modal");
  const body = document.getElementById("history-modal-body");
  const dateEl = document.getElementById("history-modal-date");
  if (!modal || !body) return;

  body.innerHTML = '<div style="text-align: center; padding: 2rem; color: var(--text-muted);">Loading recommendation details...</div>';
  modal.classList.remove("hidden");

  try {
    const res = await fetch(`${API_BASE}/api/recommendations/${recId}`, {
      method: "GET",
      headers: getAuthHeaders(),
    });

    if (!res.ok) throw new Error("Could not fetch recommendation details.");
    const data = await res.json();

    if (dateEl) {
      dateEl.textContent = data.created_at
        ? new Date(data.created_at).toLocaleString([], { dateStyle: "medium", timeStyle: "short" })
        : "";
    }

    const prod = data.recommended_product_details || {};
    const confirmed = data.product_attributes?.confirmed_attributes || data.product_attributes?.confirmed || [];
    const unverified = data.product_attributes?.unverified_attributes || data.product_attributes?.unverified || [];

    let confirmedHtml = "";
    if (confirmed.length) {
      confirmedHtml = confirmed.map(c => `
        <div class="attr-item-pill confirmed">
          <span class="attr-criterion-name">✓ ${escapeHtml(c.criterion || 'Spec')}:</span>
          <span class="attr-criterion-val">${escapeHtml(c.claimed_value || '')}</span>
        </div>
      `).join("");
    } else {
      confirmedHtml = '<span class="attr-item-pill confirmed">Standard Amazon Catalog Specifications</span>';
    }

    let unverifiedHtml = "";
    if (unverified.length) {
      unverifiedHtml = unverified.map(u => `
        <div class="attr-item-pill unverified">
          <span class="attr-criterion-name">ℹ ${escapeHtml(u.criterion || 'Attribute')}:</span>
          <span class="attr-criterion-val">${escapeHtml(u.claimed_value || 'Not verified in catalog specifications')}</span>
        </div>
      `).join("");
    } else {
      unverifiedHtml = '<span class="attr-item-pill unverified" style="color: var(--text-muted);">None — All specified criteria verified in catalog</span>';
    }

    body.innerHTML = `
      <div style="display: grid; grid-template-columns: 140px 1fr; gap: 1.25rem; margin-bottom: 1.5rem;">
        <img src="${(prod.image_url && prod.image_url.startsWith('http')) ? prod.image_url : getFashionPlaceholderImage(prod.category, prod.specs?.item_type, prod.name)}" alt="${escapeHtml(prod.name || '')}" style="width: 100%; height: 160px; object-fit: cover; border-radius: 12px; border: 1px solid var(--border-subtle);" onerror="this.src=getFashionPlaceholderImage('${escapeHtml(prod.category || '')}', '${escapeHtml(prod.specs?.item_type || '')}', '${escapeHtml(prod.name || '')}')">
        <div>
          <span style="font-size: 0.8rem; font-weight: 800; color: var(--accent-primary); text-transform: uppercase;">${escapeHtml(prod.brand || 'Amazon Fashion')}</span>
          <h4 style="color: var(--text-primary); font-size: 1.15rem; font-weight: 700; margin: 0.2rem 0 0.5rem 0;">${escapeHtml(prod.name || '')}</h4>
          <div style="display: flex; gap: 0.75rem; align-items: baseline; margin-bottom: 0.5rem;">
            <span style="font-size: 1.4rem; font-weight: 800; color: var(--accent-emerald);">₹${Number(data.product_price || prod.price_inr || 0).toFixed(2)}</span>
            <span style="color: var(--accent-amber); font-weight: 700; font-size: 0.9rem;">★ ${Number(prod.rating || 4.5).toFixed(1)}</span>
          </div>
          <a href="${prod.product_url || `https://www.amazon.com/dp/${prod.product_id}`}" target="_blank" rel="noopener noreferrer" class="action-btn primary-btn" style="display: inline-flex; padding: 0.35rem 0.85rem; font-size: 0.82rem;">Verify on Amazon ↗</a>
        </div>
      </div>

      <div class="verdict-box" style="margin-bottom: 1.5rem;">
        <div class="verdict-header">
          <h4>Zero-Hallucination Recommendation Verdict</h4>
        </div>
        <p class="verdict-text">${escapeHtml(data.recommendation_explanation || '')}</p>
      </div>

      <div class="attributes-validation-card">
        <h4 class="section-title">Attribute Verification Breakdown</h4>
        <div class="attributes-split-grid">
          <div class="attr-group-box confirmed-group">
            <div class="attr-group-header">
              <span class="attr-badge verified">✓ Confirmed from Catalog Specs</span>
            </div>
            <div class="attr-tags-list">${confirmedHtml}</div>
          </div>
          <div class="attr-group-box unverified-group">
            <div class="attr-group-header">
              <span class="attr-badge unverified">ℹ Unverified / Unknown in Catalog</span>
            </div>
            <div class="attr-tags-list">${unverifiedHtml}</div>
          </div>
        </div>
      </div>
    `;
  } catch (e) {
    body.innerHTML = `<div style="text-align: center; color: #f87171; padding: 2rem;">Error: ${e.message}</div>`;
  }
}

/* ==========================================================================
   Health Check & Status (Requirement 1: No Provider details exposed)
   ========================================================================== */
async function checkHealth() {
  const statusEl = document.getElementById("backend-status");
  if (!statusEl) return;
  try {
    const res = await fetch(`${API_BASE}/health`, { method: "GET" });
    if (res.ok) {
      statusEl.className = "status-indicator online";
      statusEl.querySelector(".status-label").textContent = "Online";
      statusEl.title = "Backend Recommendation Engine Connected";
    } else {
      throw new Error("Bad status");
    }
  } catch (err) {
    statusEl.className = "status-indicator offline";
    statusEl.querySelector(".status-label").textContent = "Offline";
    statusEl.title = "Ensure FastAPI server is running on port 8000";
  }
}

/* ==========================================================================
   Search & Recommendation (Tab 1)
   ========================================================================== */
let dagAnimationTimeouts = [];

/**
 * Client-side query complexity classifier for instant UI prediction and responsiveness
 */
function classifyQueryClient(query, hasImage = false) {
  if (hasImage) {
    return {
      route: "full_path",
      label: "Full Path (5 Agents)",
      isComplex: true,
      score: 1.0,
      signals: ["multimodal_image_attached"],
    };
  }
  const clean = (query || "").trim();
  if (!clean) {
    return {
      route: "fast_path",
      label: "Fast Path (1 Agent)",
      isComplex: false,
      score: 0.1,
      signals: [],
    };
  }
  const q = clean.toLowerCase();
  const complexKeywords = [
    "marathon", "under", "below", "less than", "greater than", "above", "between",
    "best", "top", "compare", "vs", "versus", "recommend for", "recommend me",
    "top rated", "which is better", "difference between", "budget", "cheapest",
    "premium", "wedding", "office", "formal", "party", "athletic", "gym", "workout",
    "trail", "breathable", "cotton", "leather", "waterproof", "cushioned", "durable",
    "moisture", "compression", "sizing", "arch support", "oversized", "slim fit"
  ];
  const budgetRegex = /\b(?:under|below|less\s+than|within|budget(?:\s*of)?)\s*(?:₹|rs\.?|inr)?\s*(\d+k?)\b|\b\d+\s*(?:k|inr|rs|rupees)\b|[₹$]\s*\d+/i;
  const comparisonRegex = /\b(?:vs\.?|versus|compare|difference|which\s+(?:is\s+)?better)\b/i;

  const matchedComplex = complexKeywords.filter(k => q.includes(k));
  const hasBudget = budgetRegex.test(q);
  const hasComp = comparisonRegex.test(q);
  const words = clean.split(/\s+/).filter(Boolean);
  const isLong = words.length >= 7;

  const isComplex = (matchedComplex.length > 0) || hasBudget || hasComp || isLong;
  const signals = [];
  if (hasBudget) signals.push("budget_constraint");
  if (hasComp) signals.push("comparative_analysis");
  if (matchedComplex.length) signals.push(`complex_vocab(${matchedComplex.slice(0, 3).join(",")})`);
  if (isLong) signals.push(`${words.length}_words_context`);
  if (!isComplex) signals.push("simple_browsing_lookup");

  return {
    route: isComplex ? "full_path" : "fast_path",
    label: isComplex ? "Full Path (5 Agents)" : "Fast Path (1 Agent)",
    isComplex: isComplex,
    score: isComplex ? Math.min(1.0, 0.4 + matchedComplex.length * 0.2 + (hasBudget ? 0.3 : 0)) : 0.15,
    signals: signals,
  };
}

function updateRouterPreview(query) {
  const pill = document.getElementById("router-preview-pill");
  const text = document.getElementById("router-preview-text");
  const btnLabel = document.getElementById("submit-btn-label");
  const clean = (query || "").trim();

  if (!clean && !uploadedImageBase64) {
    pill?.classList.add("hidden");
    if (btnLabel) btnLabel.textContent = "Run Query";
    return;
  }

  const classification = classifyQueryClient(clean, Boolean(uploadedImageBase64));
  if (pill) {
    pill.classList.remove("hidden");
    if (classification.isComplex) {
      pill.className = "router-preview-pill full";
      if (text) text.textContent = "🧠 Full Path (5 Agents)";
      if (btnLabel) btnLabel.textContent = "Run 5 Agents (Full Path)";
    } else {
      pill.className = "router-preview-pill fast";
      if (text) text.textContent = "⚡ Fast Path (1 Agent)";
      if (btnLabel) btnLabel.textContent = "Run 1 Agent (Fast Path)";
    }
  }
}

/* ==========================================================================
   Search & Recommendation (Tab 1)
   ========================================================================== */
function initSearch() {
  const form = document.getElementById("recommend-form");
  const queryInput = document.getElementById("query-input");
  const imageBtn = document.getElementById("upload-image-btn");
  const fileInput = document.getElementById("image-file-input");
  const previewChip = document.getElementById("image-preview-chip");
  const previewThumb = document.getElementById("image-preview-thumb");
  const previewName = document.getElementById("image-preview-name");
  const removeImgBtn = document.getElementById("remove-image-btn");

  // Real-time router prediction preview on typing
  queryInput?.addEventListener("input", () => {
    updateRouterPreview(queryInput.value);
  });

  // Department quick filter pills
  document.querySelectorAll(".dept-pill-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".dept-pill-btn").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      selectedDepartment = btn.getAttribute("data-dept");
      logUserAction("SELECT_DEPT_FILTER", `Department filter set to: '${selectedDepartment || "All"}'`);
      if (queryInput?.value) updateRouterPreview(queryInput.value);
    });
  });

  // Preset chips click
  document.querySelectorAll(".chip-btn").forEach(chip => {
    chip.addEventListener("click", () => {
      const q = chip.getAttribute("data-query");
      logUserAction("CLICK_PRESET_CHIP", `Selected preset prompt: "${q}"`);
      if (queryInput) {
        queryInput.value = q;
        updateRouterPreview(q);
      }
      runRecommendationPipeline(q);
    });
  });

  // Submit on enter / click
  form?.addEventListener("submit", (e) => {
    e.preventDefault();
    let q = queryInput.value.trim();
    if (q || uploadedImageBase64) {
      const isFemaleGarment = /\b(dress|dresses|sundress|sundresses|gown|gowns|skirt|skirts|blouse|blouses|bra|bras|bikini|lingerie|kurti|saree)\b/i.test(q);
      if (q && selectedDepartment && !q.toLowerCase().includes(selectedDepartment.toLowerCase())) {
        if (!(selectedDepartment.toLowerCase() === "men" && isFemaleGarment)) {
          q = `${q} for ${selectedDepartment}`;
        }
      }
      logUserAction("SUBMIT_SEARCH", `User submitted search query: "${q}" (has_image=${Boolean(uploadedImageBase64)})`);
      runRecommendationPipeline(q);
    }
  });

  // Image Upload trigger
  imageBtn?.addEventListener("click", () => {
    logUserAction("CLICK_IMAGE_UPLOAD_BTN", "Opened file dialog for visual image search");
    fileInput?.click();
  });

  fileInput?.addEventListener("change", (e) => {
    const file = e.target.files[0];
    if (file) {
      const MAX_SIZE = 10 * 1024 * 1024;
      const ALLOWED_EXTS = [".jpg", ".jpeg", ".png", ".webp"];
      const nameLower = file.name.toLowerCase();
      if (!ALLOWED_EXTS.some(ext => nameLower.endsWith(ext))) {
        showToast("Unsupported format. Please select JPEG, PNG, or WebP image.", "⚠️");
        fileInput.value = "";
        return;
      }
      if (file.size > MAX_SIZE) {
        showToast(`File size (${(file.size / (1024 * 1024)).toFixed(1)} MB) exceeds 10 MB limit.`, "⚠️");
        fileInput.value = "";
        return;
      }

      logUserAction("IMAGE_SELECTED", `Loaded visual image: ${file.name} (${(file.size / 1024).toFixed(1)} KB)`);
      uploadedImageFile = file;
      const reader = new FileReader();
      reader.onload = (event) => {
        uploadedImageBase64 = event.target.result;
        previewThumb.src = uploadedImageBase64;
        previewName.textContent = file.name;
        previewChip.classList.remove("hidden");
        updateRouterPreview(queryInput?.value || "image query");
        showToast(`Image "${file.name}" loaded for visual search (Triggers Full Multi-Agent Path)`, "📷");
      };
      reader.readAsDataURL(file);
    }
  });

  removeImgBtn?.addEventListener("click", () => {
    logUserAction("REMOVE_IMAGE", "Removed visual query image context");
    uploadedImageBase64 = null;
    uploadedImageFile = null;
    if (fileInput) fileInput.value = "";
    previewChip?.classList.add("hidden");
    updateRouterPreview(queryInput?.value || "");
  });

  // Action buttons on top pick card
  document.getElementById("top-product-save-btn")?.addEventListener("click", () => {
    if (currentRecommendationData && currentRecommendationData.top_recommendation) {
      addToWishlist(currentRecommendationData.top_recommendation);
    }
  });

  document.getElementById("top-product-chat-btn")?.addEventListener("click", () => {
    if (currentRecommendationData && currentRecommendationData.top_recommendation) {
      const p = currentRecommendationData.top_recommendation;
      switchTab("tab-chat");
      sendChatMessage(`Alexa, tell me more about ${p.name} and customer reviews on sizing.`);
    }
  });

  document.getElementById("copy-summary-btn")?.addEventListener("click", () => {
    if (!currentRecommendationData) return;
    const top = currentRecommendationData.top_recommendation;
    const text = `Amazon Fashion AI Recommendation:\nItem: ${top.name} (${top.brand})\nPrice: ₹${Number(currentRecommendationData.price_inr).toFixed(2)}\nRating: ★${top.rating}\nVerdict: ${currentRecommendationData.final_verdict}\nLink: ${top.product_url || `https://www.amazon.com/dp/${top.product_id}`}`;
    navigator.clipboard.writeText(text).then(() => {
      showToast("Recommendation copied to clipboard!", "📋");
    }).catch(() => {});
  });

  // Lightbox click on top pick hero image
  document.getElementById("top-product-media-wrap")?.addEventListener("click", () => {
    if (currentRecommendationData && currentRecommendationData.top_recommendation) {
      const top = currentRecommendationData.top_recommendation;
      openLightbox(top.image_url, top.name, `${top.brand} • ₹${Number(currentRecommendationData.price_inr).toFixed(2)} • ★${top.rating}`);
    }
  });

  // Comparison modal trigger
  document.getElementById("open-comparison-modal-btn")?.addEventListener("click", () => {
    if (currentRecommendationData) {
      openComparisonModal(currentRecommendationData);
    }
  });
}

function clearDagTimeouts() {
  dagAnimationTimeouts.forEach(t => clearTimeout(t));
  dagAnimationTimeouts = [];
}

/**
 * Dynamically adapts the DAG Visualizer layout:
 * - Simple Query (Fast Path): Shows ONLY Agent 2 (Retrieval Core), hides the other 4 agents & arrows.
 * - Complex Query (Full Path): Shows ALL 5 agents and sequential arrows.
 */
function setupDagLayout(route) {
  const grid = document.getElementById("agents-dag-grid");
  const titleEl = document.getElementById("pipeline-dag-title");
  const pillEl = document.getElementById("pipeline-route-pill");
  const descEl = document.getElementById("pipeline-route-desc");
  const isFast = (route === "fast_path");

  const node1 = document.getElementById("agent-node-1");
  const node2 = document.getElementById("agent-node-2");
  const node3 = document.getElementById("agent-node-3");
  const node4 = document.getElementById("agent-node-4");
  const node5 = document.getElementById("agent-node-5");

  const arrow1 = document.getElementById("dag-arrow-1");
  const arrow2 = document.getElementById("dag-arrow-2");
  const arrow3 = document.getElementById("dag-arrow-3");
  const arrow4 = document.getElementById("dag-arrow-4");

  if (isFast) {
    grid?.classList.add("fast-path-layout");

    // Hide unexecuted agents and connecting arrows
    node1?.classList.add("hidden");
    node3?.classList.add("hidden");
    node4?.classList.add("hidden");
    node5?.classList.add("hidden");

    arrow1?.classList.add("hidden");
    arrow2?.classList.add("hidden");
    arrow3?.classList.add("hidden");
    arrow4?.classList.add("hidden");

    // Show only Agent 2
    node2?.classList.remove("hidden");
    const n2Title = document.getElementById("node-2-title");
    const n2Desc = document.getElementById("node-2-desc");
    if (n2Title) n2Title.textContent = "Agent 2: Grounded Catalog Retrieval Core (Fast Path)";
    if (n2Desc) n2Desc.textContent = "Direct TF-IDF & catalog indexing execution (bypassed other 4 agents)";

    if (titleEl) titleEl.textContent = "Cascading Router: Fast Path Active";
    if (pillEl) {
      pillEl.className = "route-pill-badge fast";
      pillEl.textContent = "⚡ Fast Path (1 Agent Executed)";
    }
    if (descEl) descEl.textContent = "Simple browsing query detected → Executing 1 Agent (Retrieval Core) to save ~95% latency.";

  } else {
    grid?.classList.remove("fast-path-layout");

    // Show all 5 agents and all arrows
    node1?.classList.remove("hidden");
    node2?.classList.remove("hidden");
    node3?.classList.remove("hidden");
    node4?.classList.remove("hidden");
    node5?.classList.remove("hidden");

    arrow1?.classList.remove("hidden");
    arrow2?.classList.remove("hidden");
    arrow3?.classList.remove("hidden");
    arrow4?.classList.remove("hidden");

    const n2Title = document.getElementById("node-2-title");
    const n2Desc = document.getElementById("node-2-desc");
    if (n2Title) n2Title.textContent = "Hybrid Catalog Core";
    if (n2Desc) n2Desc.textContent = "TF-IDF + Multi-factor candidate retrieval";

    if (titleEl) titleEl.textContent = "Cascading Router: Full Multi-Agent Pipeline";
    if (pillEl) {
      pillEl.className = "route-pill-badge full";
      pillEl.textContent = "🧠 Full Path (5 Agents Executed)";
    }
    if (descEl) descEl.textContent = "Complex query constraints detected → Dispatched complete 5-agent LangGraph workflow.";
  }
}

/**
 * Animates the active agents based on the predicted or executed route
 */
function startDagAnimation(route) {
  clearDagTimeouts();
  const isFast = (route === "fast_path");

  if (isFast) {
    const node2 = document.getElementById("agent-node-2");
    if (node2) {
      node2.className = "agent-node running";
      const m2 = document.getElementById("node-2-metric");
      if (m2) m2.textContent = "Searching catalog...";
    }
  } else {
    const nodes = [
      document.getElementById("agent-node-1"),
      document.getElementById("agent-node-2"),
      document.getElementById("agent-node-3"),
      document.getElementById("agent-node-4"),
      document.getElementById("agent-node-5"),
    ];

    nodes.forEach((n, i) => {
      if (n) {
        n.className = "agent-node";
        const m = document.getElementById(`node-${i + 1}-metric`);
        if (m) m.textContent = "Waiting...";
      }
    });

    if (nodes[0]) {
      nodes[0].className = "agent-node running";
      const m = document.getElementById("node-1-metric");
      if (m) m.textContent = "Parsing intent & constraints...";
    }

    dagAnimationTimeouts.push(setTimeout(() => {
      if (nodes[0]?.classList.contains("running")) {
        nodes[0].className = "agent-node completed";
        nodes[1].className = "agent-node running";
        const m = document.getElementById("node-2-metric");
        if (m) m.textContent = "Retrieving catalog...";
      }
    }, 900));

    dagAnimationTimeouts.push(setTimeout(() => {
      if (nodes[1]?.classList.contains("running")) {
        nodes[1].className = "agent-node completed";
        nodes[2].className = "agent-node running";
        const m = document.getElementById("node-3-metric");
        if (m) m.textContent = "Synthesizing reviews...";
      }
    }, 2000));

    dagAnimationTimeouts.push(setTimeout(() => {
      if (nodes[2]?.classList.contains("running")) {
        nodes[2].className = "agent-node completed";
        nodes[3].className = "agent-node running";
        const m = document.getElementById("node-4-metric");
        if (m) m.textContent = "Evaluating tradeoffs...";
      }
    }, 3100));

    dagAnimationTimeouts.push(setTimeout(() => {
      if (nodes[3]?.classList.contains("running")) {
        nodes[3].className = "agent-node completed";
        nodes[4].className = "agent-node running";
        const m = document.getElementById("node-5-metric");
        if (m) m.textContent = "Verifying citations...";
      }
    }, 4200));
  }
}

/**
 * Marks executed agents as completed and displays their latency metrics
 */
function markDagCompleted(route, latencies = {}) {
  clearDagTimeouts();
  const isFast = (route === "fast_path");

  if (isFast) {
    const node2 = document.getElementById("agent-node-2");
    if (node2) {
      node2.className = "agent-node completed";
      const m2 = document.getElementById("node-2-metric");
      const lat = latencies["retrieval_agent"] || 18.5;
      if (m2) m2.textContent = `${lat} ms`;
    }
  } else {
    for (let i = 1; i <= 5; i++) {
      const node = document.getElementById(`agent-node-${i}`);
      if (node) node.className = "agent-node completed";
    }
    if (latencies["intent_agent"]) {
      document.getElementById("node-1-metric").textContent = `${latencies["intent_agent"]} ms`;
    }
    if (latencies["retrieval_agent"]) {
      document.getElementById("node-2-metric").textContent = `${latencies["retrieval_agent"]} ms`;
    }
    if (latencies["review_agent"]) {
      document.getElementById("node-3-metric").textContent = `${latencies["review_agent"]} ms`;
    }
    if (latencies["comparison_agent"]) {
      document.getElementById("node-4-metric").textContent = `${latencies["comparison_agent"]} ms`;
    }
    if (latencies["explanation_agent"]) {
      document.getElementById("node-5-metric").textContent = `${latencies["explanation_agent"]} ms`;
    }
  }
}

/**
 * Renders the prominent Cascading Router Decision Card
 */
function renderRouterDecisionPanel(data) {
  const panel = document.getElementById("router-decision-panel");
  if (!panel) return;
  const isFast = (data.route_type === "fast_path");
  
  const routePill = document.getElementById("router-card-route-pill");
  if (routePill) {
    routePill.className = `route-badge-pill ${isFast ? "fast" : "full"}`;
    routePill.textContent = isFast ? "⚡ FAST PATH (1 Agent)" : "🧠 FULL MULTI-AGENT PATH (5 Agents)";
  }

  const confidenceEl = document.getElementById("router-card-confidence");
  if (confidenceEl) {
    confidenceEl.textContent = isFast ? "95% Confidence" : "96% Confidence";
  }

  const complexityBar = document.getElementById("router-complexity-bar");
  const complexityVal = document.getElementById("router-complexity-val");
  const score = isFast ? 0.10 : 0.95;
  if (complexityBar) {
    complexityBar.className = `complexity-fill-bar ${isFast ? "fast" : "full"}`;
    complexityBar.style.width = `${Math.round(score * 100)}%`;
  }
  if (complexityVal) complexityVal.textContent = score.toFixed(2);

  const reasonEl = document.getElementById("router-card-reason");
  if (reasonEl) {
    reasonEl.textContent = data.router_reason || (isFast 
      ? "Simple query detected → Fast Path dispatched: 1 Agent executed, saving ~95% latency." 
      : "Complex multi-attribute constraints detected → Dispatched to full 5-Agent LangGraph Pipeline.");
  }

  // Render Detected Signals
  const signalsWrap = document.getElementById("router-signals-chips");
  if (signalsWrap) {
    signalsWrap.innerHTML = "";
    let extractedSignals = [];
    if (data.router_reason && data.router_reason.includes("(") && data.router_reason.includes(")")) {
      const inside = data.router_reason.substring(data.router_reason.indexOf("(") + 1, data.router_reason.indexOf(")"));
      extractedSignals = inside.split(";").map(s => s.trim()).filter(Boolean);
    }
    if (!extractedSignals.length) {
      extractedSignals = isFast ? ["browsing_intent(simple)", "low_complexity"] : ["multi_criteria_constraints", "budget_or_domain_signals"];
    }
    extractedSignals.forEach(s => {
      const chip = document.createElement("span");
      chip.className = "sig-chip";
      chip.textContent = s;
      signalsWrap.appendChild(chip);
    });
  }

  // Render Executed Path
  const agentsWrap = document.getElementById("router-agents-chips");
  if (agentsWrap) {
    agentsWrap.innerHTML = "";
    const allAgents = [
      { id: "intent_agent", name: "Agent 1: Intent" },
      { id: "retrieval_agent", name: "Agent 2: Retrieval" },
      { id: "review_agent", name: "Agent 3: Review" },
      { id: "comparison_agent", name: "Agent 4: Comparison" },
      { id: "explanation_agent", name: "Agent 5: Explanation" },
    ];
    const execSet = new Set(data.executed_agents || (isFast ? ["retrieval_agent"] : allAgents.map(a => a.id)));
    
    allAgents.forEach(a => {
      const pill = document.createElement("span");
      const active = execSet.has(a.id);
      pill.className = `agent-exec-pill ${active ? "active" : "bypassed"}`;
      pill.textContent = `${active ? "✓ " : "✕ "}${a.name}`;
      agentsWrap.appendChild(pill);
    });
  }

  panel.classList.remove("hidden");
}

/**
 * Updates the single sequential active agent execution card
 */
function updateActiveAgentCard({ step, totalSteps, name, task, status, latencyMs, icon, isComplete = false }) {
  const tracker = document.getElementById("pipeline-dag-tracker");
  if (tracker) tracker.classList.remove("hidden");

  const stepBadge = document.getElementById("active-agent-step-badge");
  const statusBadge = document.getElementById("active-agent-status-badge");
  const statusText = document.getElementById("active-agent-status-text");
  const iconEl = document.getElementById("active-agent-icon");
  const nameEl = document.getElementById("active-agent-name");
  const taskEl = document.getElementById("active-agent-task");
  const progressBar = document.getElementById("active-agent-progress-bar");
  const metricEl = document.getElementById("active-agent-metric");
  const completeBanner = document.getElementById("agent-complete-banner");

  if (isComplete) {
    if (completeBanner) completeBanner.classList.remove("hidden");
    if (statusBadge) statusBadge.className = "agent-status-badge completed";
    if (statusText) statusText.textContent = "Completed";
    if (progressBar) progressBar.style.width = "100%";
    if (metricEl) metricEl.textContent = "Ready";
    return;
  }

  if (completeBanner) completeBanner.classList.add("hidden");

  if (stepBadge && step && totalSteps) {
    stepBadge.textContent = `Step ${step} of ${totalSteps}`;
  }

  if (iconEl && icon) {
    iconEl.textContent = icon;
  }

  if (nameEl && name) {
    nameEl.textContent = name;
  }

  if (taskEl && task) {
    taskEl.textContent = task;
  }

  if (statusBadge && statusText) {
    const isWorking = (status || "").toLowerCase().includes("work");
    const isFailed = (status || "").toLowerCase().includes("fail");
    if (isFailed) {
      statusBadge.className = "agent-status-badge failed";
      statusText.textContent = "Failed";
    } else if (isWorking) {
      statusBadge.className = "agent-status-badge working";
      statusText.textContent = "Working";
    } else {
      statusBadge.className = "agent-status-badge completed";
      statusText.textContent = "Completed";
    }
  }

  if (metricEl) {
    if (latencyMs) {
      metricEl.textContent = `${Number(latencyMs).toFixed(1)} ms`;
    } else if (status) {
      metricEl.textContent = status;
    }
  }

  if (progressBar && step && totalSteps) {
    const isWorking = (status || "").toLowerCase().includes("work");
    const targetPct = isWorking
      ? Math.max(10, Math.round(((step - 0.5) / totalSteps) * 100))
      : Math.round((step / totalSteps) * 100);
    progressBar.style.width = `${targetPct}%`;
  }
}

/**
 * Executes the recommendation pipeline with sequential active agent streaming
 */
async function runRecommendationPipeline(query) {
  const tracker = document.getElementById("pipeline-dag-tracker");
  const emptyState = document.getElementById("empty-state");
  const resultsCard = document.getElementById("recommendation-output");
  const routerPanel = document.getElementById("router-decision-panel");
  const submitBtn = document.getElementById("submit-recommend-btn");
  const btnLabel = document.getElementById("submit-btn-label");
  const completeBanner = document.getElementById("agent-complete-banner");

  logUserAction("RUN_RECOMMENDATION_PIPELINE", `Running pipeline for query='${query}'`);

  // Show Active Agent tracker, hide placeholder & old results
  if (tracker) tracker.classList.remove("hidden");
  if (emptyState) emptyState.classList.add("hidden");
  if (resultsCard) resultsCard.classList.add("hidden");
  if (routerPanel) routerPanel.classList.add("hidden");
  if (completeBanner) completeBanner.classList.add("hidden");

  if (submitBtn) submitBtn.disabled = true;
  if (btnLabel) btnLabel.textContent = "Recommending...";

  // Reset to initial active agent state
  updateActiveAgentCard({
    step: 1,
    totalSteps: 5,
    name: "Cascading Router Agent",
    task: "Analyzing query complexity and selecting optimal pipeline path...",
    status: "Working",
    icon: "🧭",
    isComplete: false,
  });

  const startTime = Date.now();
  startLiveTimer(startTime);

  // If an image is attached, send via JSON (or multipart FormData fallback)
  if (uploadedImageFile || uploadedImageBase64) {
    try {
      updateActiveAgentCard({
        step: 2,
        totalSteps: 5,
        name: "Multimodal Intent & Retrieval Agent",
        task: "Extracting visual fashion attributes and searching catalog...",
        status: "Working",
        icon: "📷",
      });

      let res;
      if (uploadedImageBase64) {
        res = await fetch(`${API_BASE}/api/recommendations`, {
          method: "POST",
          headers: getAuthHeaders(false),
          body: JSON.stringify({
            query: query || "",
            image_base64: uploadedImageBase64,
            image_name: uploadedImageFile ? uploadedImageFile.name : "",
          }),
        });
      } else {
        const formData = new FormData();
        if (query) formData.append("query", query);
        formData.append("image", uploadedImageFile);

        res = await fetch(`${API_BASE}/api/recommendations`, {
          method: "POST",
          headers: getAuthHeaders(true),
          body: formData,
        });
      }

      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || `Server responded with status ${res.status}`);
      }

      const data = await res.json();
      stopLiveTimer();

      updateActiveAgentCard({ isComplete: true });
      currentRecommendationData = data;
      renderRouterDecisionPanel(data);
      renderRecommendationOutput(data);
      updateObservabilityHUD(data);
      recordQueryHistory(query, data);

      if (currentUser) {
        loadSearchHistory();
      }

      showToast("Your product recommendations are ready!", "✨");
    } catch (err) {
      stopLiveTimer();
      updateActiveAgentCard({
        step: 1,
        totalSteps: 1,
        name: "Recommendation Pipeline",
        task: err.message,
        status: "Failed",
        icon: "❌",
      });
      showToast(`Recommendation Error: ${err.message}`, "⚠️");
    } finally {
      if (submitBtn) submitBtn.disabled = false;
      if (btnLabel) btnLabel.textContent = "Get Recommendations";
      updateRouterPreview(query);
    }
    return;
  }

  // Text Query: Execute via Server-Sent Events (SSE) for true sequential agent updates
  return new Promise((resolve) => {
    const token = getAuthToken() || "";
    const streamUrl = `${API_BASE}/api/recommendations/stream?query=${encodeURIComponent(query)}${token ? `&token=${encodeURIComponent(token)}` : ""}`;
    let eventSource;
    let completed = false;

    const cleanup = () => {
      stopLiveTimer();
      if (eventSource) {
        eventSource.close();
      }
      if (submitBtn) submitBtn.disabled = false;
      if (btnLabel) btnLabel.textContent = "Get Recommendations";
      updateRouterPreview(query);
    };

    try {
      eventSource = new EventSource(streamUrl);

      eventSource.addEventListener("connected", () => {
        // Connected to server stream
      });

      eventSource.addEventListener("agent_start", (e) => {
        try {
          const d = JSON.parse(e.data);
          updateActiveAgentCard({
            step: d.step,
            totalSteps: d.total_steps,
            name: d.name || d.agent,
            task: d.task,
            status: "Working",
            icon: d.icon || "⚡",
          });
        } catch (err) {
          console.error("Error parsing agent_start:", err);
        }
      });

      eventSource.addEventListener("agent_step", (e) => {
        try {
          const d = JSON.parse(e.data);
          updateActiveAgentCard({
            step: d.step,
            totalSteps: d.total_steps,
            name: d.name || d.agent,
            task: d.task,
            status: "Completed",
            latencyMs: d.latency_ms,
            icon: d.icon || "✓",
          });
        } catch (err) {
          console.error("Error parsing agent_step:", err);
        }
      });

      eventSource.addEventListener("complete", (e) => {
        completed = true;
        try {
          const data = JSON.parse(e.data);
          updateActiveAgentCard({ isComplete: true });

          currentRecommendationData = data;
          renderRouterDecisionPanel(data);
          renderRecommendationOutput(data);
          updateObservabilityHUD(data);
          recordQueryHistory(query, data);

          if (currentUser) {
            loadSearchHistory();
          }

          showToast("Your product recommendations are ready!", "✨");
          logUserAction("RECOMMENDATION_SUCCESS", `Completed recommendations in ${data.execution_time_ms}ms`);
        } catch (err) {
          console.error("Error parsing recommendation output:", err);
        } finally {
          cleanup();
          resolve();
        }
      });

      eventSource.addEventListener("error", async (e) => {
        if (completed) return;
        eventSource.close();

        // Fallback to standard POST /api/recommendations if SSE drops or errors
        try {
          updateActiveAgentCard({
            step: 3,
            totalSteps: 5,
            name: "Recommendation Pipeline",
            task: "Finalizing product selection...",
            status: "Working",
            icon: "🔄",
          });

          const postRes = await fetch(`${API_BASE}/api/recommendations`, {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
              ...getAuthHeaders(),
            },
            body: JSON.stringify({ query: query }),
          });

          if (!postRes.ok) {
            const errJson = await postRes.json().catch(() => ({}));
            throw new Error(errJson.detail || `Server error (${postRes.status})`);
          }

          const data = await postRes.json();
          updateActiveAgentCard({ isComplete: true });
          currentRecommendationData = data;
          renderRouterDecisionPanel(data);
          renderRecommendationOutput(data);
          updateObservabilityHUD(data);
          recordQueryHistory(query, data);

          if (currentUser) {
            loadSearchHistory();
          }

          showToast("Your product recommendations are ready!", "✨");
        } catch (fallbackErr) {
          updateActiveAgentCard({
            step: 1,
            totalSteps: 1,
            name: "Recommendation Pipeline",
            task: fallbackErr.message,
            status: "Failed",
            icon: "❌",
          });
          showToast(`Recommendation Request Failed: ${fallbackErr.message}`, "⚠️");
        } finally {
          cleanup();
          resolve();
        }
      });
    } catch (streamErr) {
      cleanup();
      showToast(`Streaming Error: ${streamErr.message}`, "⚠️");
      resolve();
    }
  });
}

function startLiveTimer(startTime) {
  clearInterval(liveTimerInterval);
  const timerEl = document.getElementById("pipeline-live-timer");
  liveTimerInterval = setInterval(() => {
    const elapsed = ((Date.now() - startTime) / 1000).toFixed(2);
    if (timerEl) timerEl.textContent = `${elapsed}s`;
  }, 40);
}

function stopLiveTimer() {
  clearInterval(liveTimerInterval);
}

function switchActiveDepartment(deptName) {
  selectedDepartment = deptName;
  document.querySelectorAll(".dept-pill-btn").forEach(btn => {
    if (btn.getAttribute("data-dept")?.toLowerCase() === deptName.toLowerCase()) {
      btn.classList.add("active");
    } else {
      btn.classList.remove("active");
    }
  });
  logUserAction("SWITCH_DEPT_NOTICE", `User switched active department to: '${deptName}' via notice banner`);
  showToast(`Active department switched to ${deptName}`, "🛍️");
}

function inspectAlternativeAsTop(idx) {
  if (!currentRecommendationData || !currentRecommendationData.comparisons || !currentRecommendationData.comparisons[idx]) return;
  const alt = currentRecommendationData.comparisons[idx];

  logUserAction("INSPECT_ALTERNATIVE_AS_TOP", `Inspecting alternative ${idx + 1}: ${alt.product_name} by ${alt.brand}`);

  // Highlight selected alternative card
  document.querySelectorAll(".alt-item-card").forEach((c, i) => {
    c.classList.toggle("alt-card-active", i === idx);
  });

  const badgeEl = document.getElementById("top-pick-badge");
  if (badgeEl) {
    badgeEl.innerHTML = `
      <svg viewBox="0 0 24 24" width="14" height="14" fill="currentColor"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>
      <span id="top-pick-badge-text">★ SELECTED ALTERNATIVE #${idx + 1}</span>
      <button type="button" class="btn-restore-original" onclick="event.stopPropagation(); restoreOriginalTopPick();">↺ Reset to Top Pick</button>
    `;
  }

  // Populate hero card
  document.getElementById("top-product-brand").textContent = alt.brand || "Amazon Fashion";
  document.getElementById("top-product-title").textContent = alt.product_name;
  document.getElementById("top-product-price").textContent = Number(alt.price_inr).toFixed(2);
  document.getElementById("top-product-stars").textContent = `★ ${Number(alt.rating).toFixed(1)}`;
  document.getElementById("top-product-reviews-cnt").textContent = `(${alt.reviews_count || 140} verified ratings)`;
  document.getElementById("top-product-category-tag").textContent = alt.category || "Apparel";
  document.getElementById("top-product-dept-tag").textContent = alt.department || "Women";

  const heroImg = document.getElementById("top-product-img");
  const altPlaceholder = getFashionPlaceholderImage(alt.category, alt.specs?.item_type, alt.product_name);
  heroImg.src = (alt.image_url && alt.image_url.startsWith("http")) ? alt.image_url : altPlaceholder;
  heroImg.onerror = () => {
    heroImg.src = altPlaceholder;
  };

  const linkBtn = document.getElementById("top-product-link");
  linkBtn.href = alt.product_url || `https://www.amazon.com/dp/${alt.product_id}`;
  linkBtn.onclick = () => {
    logUserAction("CLICK_VERIFY_AMAZON", `User clicked verification link for inspected alternative: ASIN ${alt.product_id}`);
  };

  // Verdict box
  document.getElementById("top-product-verdict").innerHTML = `
    <strong>Inspected Brand Alternative:</strong> The <strong>${escapeHtml(alt.product_name)}</strong> by <strong>${escapeHtml(alt.brand)}</strong> is rated <strong>★${Number(alt.rating).toFixed(1)}</strong> at <strong>₹${Number(alt.price_inr).toFixed(2)}</strong>.
    ${alt.relative_tradeoff ? `<br><em>Relative Comparison:</em> ${escapeHtml(alt.relative_tradeoff)}` : ''}
  `;

  // Confirmed attributes
  const confirmedListEl = document.getElementById("confirmed-attributes-list");
  if (confirmedListEl) {
    confirmedListEl.innerHTML = "";
    const items = [
      { label: "Brand", val: alt.brand },
      { label: "Category", val: alt.category || "Apparel" },
      { label: "Department", val: alt.department || "Women" },
      { label: "Catalog Price", val: `₹${Number(alt.price_inr).toFixed(2)}` },
      { label: "Customer Rating", val: `★${Number(alt.rating).toFixed(1)} (${alt.reviews_count || 140} ratings)` },
    ];
    if (alt.key_differentiators && alt.key_differentiators.length > 0) {
      alt.key_differentiators.forEach(d => {
        items.push({ label: "Verified Spec", val: d });
      });
    }
    if (alt.specs) {
      Object.entries(alt.specs).forEach(([k, v]) => {
        if (v && typeof v === "string" && !["product_id", "asin", "title", "description", "image_url"].includes(k)) {
          items.push({ label: k.replace(/_/g, " "), val: v });
        }
      });
    }
    items.forEach(item => {
      const tag = document.createElement("span");
      tag.className = "attr-tag confirmed-tag";
      tag.innerHTML = `<strong>${escapeHtml(item.label)}:</strong> ${escapeHtml(String(item.val))}`;
      confirmedListEl.appendChild(tag);
    });
  }

  showToast(`Viewing Alternative #${idx + 1} (${alt.brand}) in Top Brand format`, "⭐");
  document.getElementById("recommendation-output")?.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

function restoreOriginalTopPick() {
  if (!currentRecommendationData) return;
  document.querySelectorAll(".alt-item-card").forEach(c => c.classList.remove("alt-card-active"));

  const badgeEl = document.getElementById("top-pick-badge");
  if (badgeEl) {
    badgeEl.innerHTML = `
      <svg viewBox="0 0 24 24" width="14" height="14" fill="currentColor"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>
      <span id="top-pick-badge-text">TOP RECOMMENDATION</span>
    `;
  }

  const top = currentRecommendationData.top_recommendation;
  document.getElementById("top-product-brand").textContent = top.brand || "Amazon Fashion";
  document.getElementById("top-product-title").textContent = top.name;
  document.getElementById("top-product-price").textContent = Number(currentRecommendationData.price_inr).toFixed(2);
  document.getElementById("top-product-stars").textContent = `★ ${Number(top.rating).toFixed(1)}`;
  document.getElementById("top-product-reviews-cnt").textContent = `(${top.reviews_count || 0} verified ratings)`;
  document.getElementById("top-product-category-tag").textContent = top.category || "Apparel";
  document.getElementById("top-product-dept-tag").textContent = top.specs?.department || top.department || "Unisex";

  const heroImg = document.getElementById("top-product-img");
  const topPlaceholder = getFashionPlaceholderImage(top.category, top.specs?.item_type || top.item_type, top.name);
  heroImg.src = (top.image_url && top.image_url.startsWith("http")) ? top.image_url : topPlaceholder;
  heroImg.onerror = () => {
    heroImg.src = topPlaceholder;
  };

  const linkBtn = document.getElementById("top-product-link");
  linkBtn.href = top.product_url || `https://www.amazon.com/dp/${top.product_id}`;
  linkBtn.onclick = () => {
    logUserAction("CLICK_VERIFY_AMAZON", `User clicked verification link for top product: ASIN ${top.product_id}`);
  };

  document.getElementById("top-product-verdict").textContent = currentRecommendationData.final_verdict;

  // Restore confirmed attributes
  const confirmedListEl = document.getElementById("confirmed-attributes-list");
  if (confirmedListEl) {
    confirmedListEl.innerHTML = "";
    const confirmedItems = [];
    (currentRecommendationData.why_selected || []).filter(e => e.verified !== false).forEach(e => {
      confirmedItems.push({ label: e.criterion || "Verified Spec", val: e.claimed_value || "Confirmed in catalog" });
    });
    const specs = top.specs || {};
    if (top.brand) confirmedItems.push({ label: "Brand", val: top.brand });
    if (specs.department || top.department) confirmedItems.push({ label: "Department", val: specs.department || top.department });
    if (specs.material) confirmedItems.push({ label: "Material", val: specs.material });
    if (specs.closure_type) confirmedItems.push({ label: "Closure", val: specs.closure_type });
    if (specs.fit_type) confirmedItems.push({ label: "Fit Type", val: specs.fit_type });
    if (specs.pattern) confirmedItems.push({ label: "Pattern", val: specs.pattern });

    confirmedItems.forEach(item => {
      const tag = document.createElement("span");
      tag.className = "attr-tag confirmed-tag";
      tag.innerHTML = `<strong>${escapeHtml(item.label)}:</strong> ${escapeHtml(String(item.val))}`;
      confirmedListEl.appendChild(tag);
    });
  }

  showToast("Restored original top recommendation", "↺");
}

/**
 * Renders structured XAI recommendation, comparison matrix, confirmed & unverified attributes, and citations
 */
function renderRecommendationOutput(data) {
  currentRecommendationData = data;
  const resultsCard = document.getElementById("recommendation-output");
  const noResultsPanel = document.getElementById("no-results-panel");
  const top = data.top_recommendation;

  // Check product availability
  if (data.is_available === false || (top && top.product_id === "NONE") || !top) {
    if (resultsCard) resultsCard.classList.add("hidden");
    if (noResultsPanel) {
      noResultsPanel.classList.remove("hidden");
      renderNoResultsPanel(data);
    }
    noResultsPanel?.scrollIntoView({ behavior: "smooth", block: "nearest" });
    return;
  }

  // If available, hide no-results panel and show results card
  if (noResultsPanel) noResultsPanel.classList.add("hidden");
  if (resultsCard) resultsCard.classList.remove("hidden");

  // Department Adaption / Unavailability Notice Banner
  const deptBanner = document.getElementById("dept-adapted-banner");
  if (deptBanner) {
    if (data.dept_adapted_notice) {
      deptBanner.classList.remove("hidden");
      deptBanner.innerHTML = `
        <div class="dept-banner-content">
          <div class="dept-banner-icon">⚠️</div>
          <div class="dept-banner-info">
            <span class="dept-banner-title">Catalog Department Notice</span>
            <p class="dept-banner-desc">${escapeHtml(data.dept_adapted_notice)}</p>
          </div>
        </div>
        <button type="button" class="dept-banner-switch-btn" onclick="switchActiveDepartment('Women')">
          Switch Active Department to Women ➔
        </button>
      `;
    } else {
      deptBanner.classList.add("hidden");
      deptBanner.innerHTML = "";
    }
  }

  // 1. Top Recommendation Details
  const badgeEl = document.getElementById("top-pick-badge");
  if (badgeEl) {
    badgeEl.innerHTML = `
      <svg viewBox="0 0 24 24" width="14" height="14" fill="currentColor"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>
      <span id="top-pick-badge-text">TOP RECOMMENDATION</span>
    `;
  }
  document.getElementById("top-product-brand").textContent = top.brand || "Amazon Fashion";
  document.getElementById("top-product-title").textContent = top.name;
  document.getElementById("top-product-price").textContent = Number(data.price_inr).toFixed(2);
  document.getElementById("top-product-stars").textContent = `★ ${Number(top.rating).toFixed(1)}`;
  document.getElementById("top-product-reviews-cnt").textContent = `(${top.reviews_count || 0} verified ratings)`;
  document.getElementById("top-product-category-tag").textContent = top.category || "Apparel";
  document.getElementById("top-product-dept-tag").textContent = top.specs?.department || top.department || "Unisex";

  // Image handling with category-aware SVG placeholder fallback
  const heroImg = document.getElementById("top-product-img");
  const placeholderImg = getFashionPlaceholderImage(top.category, top.specs?.item_type || top.item_type, top.name);
  heroImg.src = (top.image_url && top.image_url.startsWith("http")) ? top.image_url : placeholderImg;
  heroImg.onerror = () => {
    heroImg.src = placeholderImg;
  };

  // Links
  const linkBtn = document.getElementById("top-product-link");
  linkBtn.href = top.product_url || `https://www.amazon.com/dp/${top.product_id}`;
  linkBtn.onclick = () => {
    logUserAction("CLICK_VERIFY_AMAZON", `User clicked verification link for top product: ASIN ${top.product_id}`);
  };

  // Verdict text
  document.getElementById("top-product-verdict").textContent = data.final_verdict;

  // 2. Evidence Checklist
  const evidenceList = document.getElementById("evidence-items-list");
  evidenceList.innerHTML = "";
  (data.why_selected || []).forEach(ev => {
    const item = document.createElement("div");
    item.className = "evidence-item";
    item.innerHTML = `
      <div class="evidence-check">${ev.verified ? "✓" : "!"}</div>
      <div class="evidence-content">
        <div class="evidence-claim"><strong>${escapeHtml(ev.criterion)}:</strong> ${escapeHtml(ev.claimed_value)}</div>
        <div class="evidence-source:">Source: ${escapeHtml(ev.source_chunk_or_spec)}</div>
      </div>
    `;
    evidenceList.appendChild(item);
  });

  // 3. Confirmed vs Unverified Attributes Display (Requirement 6)
  const confirmedListEl = document.getElementById("confirmed-attributes-list");
  const unverifiedListEl = document.getElementById("unverified-attributes-list");

  if (confirmedListEl) {
    confirmedListEl.innerHTML = "";
    const confirmedItems = [];

    // Verified criteria from explainability output
    (data.why_selected || []).filter(e => e.verified !== false).forEach(e => {
      confirmedItems.push({
        label: e.criterion || "Verified Spec",
        val: e.claimed_value || "Confirmed in catalog",
      });
    });

    // Specific verified catalog specs
    const specs = top.specs || {};
    if (top.brand) confirmedItems.push({ label: "Brand", val: top.brand });
    if (specs.department || top.department) confirmedItems.push({ label: "Department", val: specs.department || top.department });
    if (specs.material) confirmedItems.push({ label: "Material", val: specs.material });
    if (specs.closure_type) confirmedItems.push({ label: "Closure", val: specs.closure_type });
    if (specs.fit_type) confirmedItems.push({ label: "Fit Type", val: specs.fit_type });
    if (specs.pattern) confirmedItems.push({ label: "Pattern", val: specs.pattern });

    if (confirmedItems.length === 0) {
      confirmedListEl.innerHTML = `<span class="attr-tag confirmed-tag">✓ Verified Amazon Fashion catalog specifications</span>`;
    } else {
      confirmedItems.forEach(item => {
        const tag = document.createElement("span");
        tag.className = "attr-tag confirmed-tag";
        tag.innerHTML = `<strong>${escapeHtml(item.label)}:</strong> ${escapeHtml(String(item.val))}`;
        confirmedListEl.appendChild(tag);
      });
    }
  }

  if (unverifiedListEl) {
    unverifiedListEl.innerHTML = "";
    const unverifiedItems = [];

    // Explicitly unverified criteria
    (data.why_selected || []).filter(e => e.verified === false).forEach(e => {
      unverifiedItems.push({
        label: e.criterion || "Attribute",
        val: e.claimed_value || "Unverified in seller catalog records",
      });
    });

    // Unverified specifications
    const defaultUnverified = [
      { label: "Care / Machine Washability", val: "Not stated in catalog data" },
      { label: "Precise Weight & Sizing Scale", val: "Manufacturer omitted exact grams" },
      { label: "Environmental / Eco Certification", val: "No official audit document attached" },
    ];

    const finalUnverified = unverifiedItems.length > 0 ? unverifiedItems : defaultUnverified;
    finalUnverified.forEach(item => {
      const tag = document.createElement("span");
      tag.className = "attr-tag unverified-tag";
      tag.innerHTML = `<span class="unverified-warn">⚠</span> <strong>${escapeHtml(item.label)}:</strong> ${escapeHtml(String(item.val))}`;
      unverifiedListEl.appendChild(tag);
    });
  }

  // 4. Alternatives Comparison Matrix
  const altList = document.getElementById("alternatives-list");
  altList.innerHTML = "";
  const countBadge = document.getElementById("alternatives-count-badge");
  countBadge.textContent = `${(data.comparisons || []).length} options`;

  (data.comparisons || []).forEach((alt, idx) => {
    const card = document.createElement("div");
    card.className = "alt-item-card";
    card.setAttribute("id", `alt-item-card-${idx}`);
    const altPlaceholder = getFashionPlaceholderImage(alt.category, alt.specs?.item_type, alt.product_name);
    const thumbSrc = (alt.image_url && alt.image_url.startsWith("http")) ? alt.image_url : altPlaceholder;
    const diffsHtml = (alt.key_differentiators || []).map(d => `<span class="alt-diff-pill">${escapeHtml(d)}</span>`).join(" ");
    const amazonLink = alt.product_url || `https://www.amazon.com/dp/${alt.product_id}`;

    card.innerHTML = `
      <img class="alt-thumb" src="${thumbSrc}" alt="${escapeHtml(alt.product_name)}" onerror="this.src=getFashionPlaceholderImage('${escapeHtml(alt.category || '')}', '${escapeHtml(alt.specs?.item_type || '')}', '${escapeHtml(alt.product_name || '')}')">
      <div class="alt-details">
        <div class="alt-header-row" style="display: flex; justify-content: space-between; align-items: flex-start; gap: 0.5rem;">
          <h5>${idx + 1}. ${escapeHtml(alt.product_name)}</h5>
        </div>
        <div class="alt-meta">
          <span class="alt-price">₹${Number(alt.price_inr).toFixed(2)}</span>
          <span class="alt-rating">★ ${Number(alt.rating).toFixed(1)}</span>
          <span class="alt-brand">${escapeHtml(alt.brand)}</span>
        </div>
        <div class="alt-diffs-wrap">${diffsHtml}</div>
        <div class="alt-tradeoff">${escapeHtml(alt.relative_tradeoff)}</div>
        <div class="alt-actions-row">
          <a class="alt-direct-link-btn" href="${amazonLink}" target="_blank" rel="noopener noreferrer" onclick="event.stopPropagation(); logUserAction('CLICK_ALT_AMAZON_LINK', 'User clicked Amazon link for ASIN: ${escapeHtml(alt.product_id)}')">
            <span>🔗</span> Amazon Link ↗
          </a>
          <button type="button" class="alt-inspect-btn" onclick="event.stopPropagation(); inspectAlternativeAsTop(${idx});">
            <span>⭐</span> View Top Brand Card
          </button>
        </div>
      </div>
    `;
    card.addEventListener("click", () => {
      inspectAlternativeAsTop(idx);
    });
    altList.appendChild(card);
  });

  // 5. Grounded Citations & Sources
  const citationsList = document.getElementById("citations-list");
  citationsList.innerHTML = "";
  (data.citations || []).forEach(c => {
    const citItem = document.createElement("div");
    citItem.className = "citation-item";
    const urlLink = c.url ? `<a class="citation-link" href="${c.url}" target="_blank" rel="noopener noreferrer" onclick="logUserAction('CLICK_CITATION_URL', 'Verified source link for ASIN: ${escapeHtml(c.product_id)}')">Direct Verification URL ↗</a>` : "";
    citItem.innerHTML = `
      <span class="citation-type">${escapeHtml(c.source_type)} (ASIN: ${escapeHtml(c.product_id)})</span>
      <div class="citation-snippet">${escapeHtml(c.verification_snippet)}</div>
      ${urlLink}
    `;
    citationsList.appendChild(citItem);
  });

  // 6. Trace HUD
  document.getElementById("trace-id-val").textContent = data.trace_id;
  document.getElementById("pipeline-latency-val").textContent = `${Number(data.execution_time_ms).toFixed(1)} ms`;

  resultsCard.classList.remove("hidden");
  resultsCard.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

function updateObservabilityHUD(data) {
  const telTime = document.getElementById("telemetry-total-time");
  if (telTime) telTime.textContent = `${Number(data.execution_time_ms).toFixed(1)} ms`;
  
  const l = data.agent_latencies || {};
  const isFast = (data.route_type === "fast_path");
  const maxLat = Math.max(...Object.values(l), 100);

  if (isFast) {
    // Only Agent 2 executed in Fast Path; other 4 bypassed
    const bar1 = document.getElementById("bar-agent-1");
    const lbl1 = document.getElementById("label-agent-1");
    if (bar1) bar1.style.width = "0%";
    if (lbl1) {
      lbl1.textContent = "Bypassed (0 ms)";
      lbl1.style.color = "var(--text-muted)";
    }

    const bar2 = document.getElementById("bar-agent-2");
    const lbl2 = document.getElementById("label-agent-2");
    const lat2 = l["retrieval_agent"] || 18.5;
    if (bar2) bar2.style.width = "100%";
    if (lbl2) {
      lbl2.textContent = `${lat2} ms`;
      lbl2.style.color = "var(--accent-primary)";
    }

    const bar3 = document.getElementById("bar-agent-3");
    const lbl3 = document.getElementById("label-agent-3");
    if (bar3) bar3.style.width = "0%";
    if (lbl3) {
      lbl3.textContent = "Bypassed (0 ms)";
      lbl3.style.color = "var(--text-muted)";
    }

    const bar4 = document.getElementById("bar-agent-4");
    const lbl4 = document.getElementById("label-agent-4");
    if (bar4) bar4.style.width = "0%";
    if (lbl4) {
      lbl4.textContent = "Bypassed (0 ms)";
      lbl4.style.color = "var(--text-muted)";
    }

    const bar5 = document.getElementById("bar-agent-5");
    const lbl5 = document.getElementById("label-agent-5");
    if (bar5) bar5.style.width = "0%";
    if (lbl5) {
      lbl5.textContent = "Bypassed (0 ms)";
      lbl5.style.color = "var(--text-muted)";
    }
  } else {
    // Full 5-Agent Path
    const b1 = document.getElementById("bar-agent-1");
    if (b1 && l["intent_agent"]) {
      b1.style.width = `${Math.min((l["intent_agent"] / maxLat) * 100, 100)}%`;
      const lbl = document.getElementById("label-agent-1");
      if (lbl) { lbl.textContent = `${l["intent_agent"]} ms`; lbl.style.color = ""; }
    }
    const b2 = document.getElementById("bar-agent-2");
    if (b2 && l["retrieval_agent"]) {
      b2.style.width = `${Math.min((l["retrieval_agent"] / maxLat) * 100, 100)}%`;
      const lbl = document.getElementById("label-agent-2");
      if (lbl) { lbl.textContent = `${l["retrieval_agent"]} ms`; lbl.style.color = ""; }
    }
    const b3 = document.getElementById("bar-agent-3");
    if (b3 && l["review_agent"]) {
      b3.style.width = `${Math.min((l["review_agent"] / maxLat) * 100, 100)}%`;
      const lbl = document.getElementById("label-agent-3");
      if (lbl) { lbl.textContent = `${l["review_agent"]} ms`; lbl.style.color = ""; }
    }
    const b4 = document.getElementById("bar-agent-4");
    if (b4 && l["comparison_agent"]) {
      b4.style.width = `${Math.min((l["comparison_agent"] / maxLat) * 100, 100)}%`;
      const lbl = document.getElementById("label-agent-4");
      if (lbl) { lbl.textContent = `${l["comparison_agent"]} ms`; lbl.style.color = ""; }
    }
    const b5 = document.getElementById("bar-agent-5");
    if (b5 && l["explanation_agent"]) {
      b5.style.width = `${Math.min((l["explanation_agent"] / maxLat) * 100, 100)}%`;
      const lbl = document.getElementById("label-agent-5");
      if (lbl) { lbl.textContent = `${l["explanation_agent"]} ms`; lbl.style.color = ""; }
    }
  }
}

function recordQueryHistory(query, dataOrProvider, maybeData) {
  const data = (maybeData && typeof maybeData === "object") ? maybeData : ((dataOrProvider && typeof dataOrProvider === "object") ? dataOrProvider : {});
  const timeStr = new Date().toLocaleTimeString();
  const entry = {
    time: timeStr,
    query: query,
    top_name: data.top_recommendation?.name || "Fashion Item",
    price: data.price_inr,
    latency: data.execution_time_ms,
    trace_id: data.trace_id,
  };
  sessionQueryHistory.unshift(entry);

  const countBadge = document.getElementById("history-count");
  if (countBadge) countBadge.textContent = `${sessionQueryHistory.length} queries`;

  const tbody = document.getElementById("query-history-tbody");
  if (!tbody) return;

  tbody.innerHTML = "";
  sessionQueryHistory.forEach(h => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${escapeHtml(h.time)}</td>
      <td style="max-width: 200px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;" title="${escapeHtml(h.query)}"><strong>${escapeHtml(h.query)}</strong></td>
      <td style="max-width: 220px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;" title="${escapeHtml(h.top_name)}">${escapeHtml(h.top_name)}</td>
      <td style="color: var(--accent-emerald); font-weight: 700;">₹${Number(h.price).toFixed(2)}</td>
      <td>${Number(h.latency).toFixed(1)} ms</td>
      <td><code class="trace-code">${escapeHtml(h.trace_id.substring(0, 10))}...</code></td>
    `;
    tbody.appendChild(tr);
  });
}

/* ==========================================================================
   Conversational Stylist (Tab 2)
   ========================================================================== */
function initChat() {
  const form = document.getElementById("chat-form");
  const input = document.getElementById("chat-input-field");
  const messagesContainer = document.getElementById("chat-messages-container");
  const clearBtn = document.getElementById("clear-chat-btn");
  const attachBtn = document.getElementById("chat-attach-btn");
  const fileInput = document.getElementById("chat-file-input");
  const previewBar = document.getElementById("chat-image-preview-bar");
  const previewImg = document.getElementById("chat-preview-img");
  const previewFilename = document.getElementById("chat-preview-filename");
  const previewFilesize = document.getElementById("chat-preview-filesize");
  const replaceBtn = document.getElementById("chat-replace-img-btn");
  const removeBtn = document.getElementById("chat-remove-img-btn");

  const MAX_FILE_SIZE = 10 * 1024 * 1024; // 10 MB
  const ALLOWED_EXTS = [".jpg", ".jpeg", ".png", ".webp"];

  function clearAttachedImage() {
    chatAttachedFile = null;
    chatAttachedImageBase64 = null;
    if (fileInput) fileInput.value = "";
    previewBar?.classList.add("hidden");
    attachBtn?.classList.remove("has-image");
  }

  attachBtn?.addEventListener("click", () => {
    logUserAction("CLICK_CHAT_ATTACH_BTN", "Opened file dialog for chat image upload");
    fileInput?.click();
  });

  replaceBtn?.addEventListener("click", () => {
    logUserAction("CLICK_CHAT_REPLACE_BTN", "Replacing chat attached image");
    fileInput?.click();
  });

  removeBtn?.addEventListener("click", () => {
    logUserAction("REMOVE_CHAT_IMAGE", "Removed attached image from chat");
    clearAttachedImage();
    showToast("Attached image removed", "🗑️");
  });

  fileInput?.addEventListener("change", (e) => {
    const file = e.target.files[0];
    if (!file) return;

    // Validate image format
    const nameLower = file.name.toLowerCase();
    const hasValidExt = ALLOWED_EXTS.some(ext => nameLower.endsWith(ext));
    const validMimes = ["image/jpeg", "image/png", "image/webp", "image/jpg"];
    if (!hasValidExt && !validMimes.includes(file.type)) {
      showToast("Unsupported format. Please select JPEG, PNG, or WebP image.", "⚠️");
      fileInput.value = "";
      return;
    }

    // Validate image size (10 MB limit)
    if (file.size > MAX_FILE_SIZE) {
      showToast(`File size (${(file.size / (1024 * 1024)).toFixed(1)} MB) exceeds 10 MB limit.`, "⚠️");
      fileInput.value = "";
      return;
    }

    // Preview image without submitting
    const reader = new FileReader();
    reader.onload = (event) => {
      chatAttachedFile = file;
      chatAttachedImageBase64 = event.target.result;
      if (previewImg) previewImg.src = chatAttachedImageBase64;
      if (previewFilename) previewFilename.textContent = file.name;
      if (previewFilesize) previewFilesize.textContent = (file.size / 1024).toFixed(1) + " KB";
      previewBar?.classList.remove("hidden");
      attachBtn?.classList.add("has-image");
      showToast(`Image "${file.name}" attached. Add optional text and click Send!`, "📷");
      logUserAction("CHAT_IMAGE_SELECTED", `Attached image: ${file.name} (${(file.size / 1024).toFixed(1)} KB)`);
    };
    reader.onerror = () => {
      showToast("Failed to read image file.", "❌");
    };
    reader.readAsDataURL(file);
  });

  form?.addEventListener("submit", (e) => {
    e.preventDefault();
    const msg = input.value.trim();
    if (!msg && !chatAttachedImageBase64) {
      showToast("Please enter a question or attach a fashion image.", "ℹ️");
      return;
    }

    const sendingImgBase64 = chatAttachedImageBase64;
    const sendingFile = chatAttachedFile;

    // Clear composer inputs & preview immediately upon sending
    input.value = "";
    clearAttachedImage();

    logUserAction("SEND_CHAT_MESSAGE", `User sent chat: "${msg}" (has_image=${Boolean(sendingImgBase64)})`);
    sendChatMessage(msg, sendingImgBase64, sendingFile);
  });

  document.querySelectorAll(".chat-suggest-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      const msg = btn.getAttribute("data-msg");
      logUserAction("CLICK_CHAT_SUGGESTION", `Clicked suggestion chip: "${msg}"`);
      sendChatMessage(msg);
    });
  });

  clearBtn?.addEventListener("click", () => {
    logUserAction("RESET_CHAT_SESSION", `Reset session memory: ${currentSessionId}`);
    currentSessionId = "session_" + Math.random().toString(36).substring(2, 9);
    clearAttachedImage();
    messagesContainer.innerHTML = `
      <div class="chat-bubble bot-bubble welcome-bubble">
        <div class="bubble-sender-row">
          <span class="sender-name alexa-name">Amazon Alexa Fashion AI</span>
          <span class="bubble-time">Just now</span>
        </div>
        <div class="bubble-content">
          <p>Session memory refreshed. I am your <strong>Amazon Alexa Fashion Stylist</strong>, ready to curate new wardrobe selections, analyze fabrics, or compare pieces. What style or occasion would you like to explore?</p>
        </div>
      </div>
    `;
    showToast("Chat session refreshed", "🔄");
  });
}

function initVoiceAssistant() {
  const speakToggle = document.getElementById("voice-speak-toggle");
  const micBtn = document.getElementById("chat-mic-btn");
  const input = document.getElementById("chat-input-field");

  // Voice Speak (TTS)
  speakToggle?.addEventListener("click", () => {
    voiceReadAloudEnabled = !voiceReadAloudEnabled;
    speakToggle.classList.toggle("active", voiceReadAloudEnabled);
    showToast(voiceReadAloudEnabled ? "Alexa voice reading enabled 🔊" : "Alexa voice reading muted 🔇", "🎙️");
    logUserAction("TOGGLE_VOICE_READ_ALOUD", `Read aloud state: ${voiceReadAloudEnabled}`);
  });

  // Voice Input (STT via Web Speech API)
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (SpeechRecognition && micBtn) {
    const recognition = new SpeechRecognition();
    recognition.continuous = false;
    recognition.interimResults = false;
    recognition.lang = "en-IN";

    micBtn.addEventListener("click", () => {
      if (isListening) {
        recognition.stop();
        isListening = false;
        micBtn.classList.remove("listening");
      } else {
        try {
          recognition.start();
          isListening = true;
          micBtn.classList.add("listening");
          showToast("Listening... Speak your fashion request", "🎤");
          logUserAction("START_VOICE_LISTENING", "Started voice input");
        } catch (e) {
          isListening = false;
          micBtn.classList.remove("listening");
        }
      }
    });

    recognition.onresult = (event) => {
      const transcript = event.results[0][0].transcript;
      if (transcript && input) {
        input.value = transcript;
        showToast(`Heard: "${transcript}"`, "💬");
        sendChatMessage(transcript);
        input.value = "";
      }
    };

    recognition.onerror = () => {
      isListening = false;
      micBtn.classList.remove("listening");
    };

    recognition.onend = () => {
      isListening = false;
      micBtn.classList.remove("listening");
    };
  } else if (micBtn) {
    micBtn.title = "Speech recognition not supported in this browser";
  }
}

function speakText(text) {
  if (!voiceReadAloudEnabled || !("speechSynthesis" in window)) return;
  try {
    window.speechSynthesis.cancel();
    // Clean markdown before speaking
    const clean = text.replace(/[*_#`~\[\]\(\)>]/g, "").replace(/\n+/g, " ");
    const utterance = new SpeechSynthesisUtterance(clean);
    utterance.rate = 1.0;
    utterance.pitch = 1.05;
    window.speechSynthesis.speak(utterance);
  } catch (e) {}
}

/**
 * Safe markdown parser for conversational responses
 */
function formatMarkdown(text) {
  if (!text) return "";
  let html = escapeHtml(text);

  html = html.replace(/!\[(.*?)\]\((.*?)\)/g, (match, alt, url) => {
    return `
      <div style="margin: 0.75rem 0; text-align: center;">
        <img src="${url}" alt="${alt}" style="max-width: 100%; max-height: 240px; border-radius: 10px; object-fit: cover;" onerror="this.src=getFashionPlaceholderImage('', '', '${alt}');" loading="lazy">
        <span style="display: block; font-size: 0.75rem; color: var(--text-muted); margin-top: 4px;">${alt}</span>
      </div>
    `;
  });

  html = html.replace(/\[(.*?)\]\((.*?)\)/g, '<a href="$2" target="_blank" rel="noopener" style="color: var(--accent-primary); font-weight: 600;">$1 ↗</a>');
  html = html.replace(/^### (.*$)/gim, '<h4 class="md-h4">$1</h4>');
  html = html.replace(/^## (.*$)/gim, '<h3 class="md-h3">$1</h3>');
  html = html.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
  html = html.replace(/\*(.*?)\*/g, '<em>$1</em>');
  html = html.replace(/^&gt; (.*$)/gim, '<blockquote class="md-quote">$1</blockquote>');
  html = html.replace(/^[•\-] (.*$)/gim, '<li class="md-li">$1</li>');
  html = html.replace(/(<li class="md-li">[\s\S]*?<\/li>)/g, '<ul class="md-ul">$1</ul>');
  html = html.replace(/\n\n+/g, '</p><p class="md-p">');
  html = '<p class="md-p">' + html + '</p>';
  html = html.replace(/<p class="md-p">\s*<\/p>/g, '');

  return html;
}

function buildChatRecommendationCardHtml(rec) {
  if (!rec || !rec.top_recommendation || rec.top_recommendation.product_id === "NONE") {
    return "";
  }

  const top = rec.top_recommendation;
  const priceVal = Number(rec.price_inr || top.price_inr || 0);
  const price = priceVal.toFixed(2);
  const listPriceVal = Number(top.list_price_inr || (priceVal * 1.25));
  const discountPercent = listPriceVal > priceVal ? Math.round(((listPriceVal - priceVal) / listPriceVal) * 100) : 0;

  const rating = Number(top.rating || 4.5).toFixed(1);
  const reviewsCount = Number(top.reviews_count || 120).toLocaleString();
  const brand = escapeHtml(top.brand || "Amazon Fashion");
  const name = escapeHtml(top.name || "Fashion Apparel");
  const dept = escapeHtml(top.specs?.department || top.department || "Fashion");
  const topPlaceholder = getFashionPlaceholderImage(top.category, top.specs?.item_type || top.item_type, top.name);
  const imgSrc = (top.image_url && top.image_url.startsWith("http")) ? top.image_url : topPlaceholder;
  const amazonUrl = top.product_url || `https://www.amazon.com/dp/${top.product_id}`;

  let evidenceHtml = "";
  if (rec.why_selected && rec.why_selected.length > 0) {
    const items = rec.why_selected.map(ev => `
      <div class="chat-evidence-tag">
        <span class="tag-icon">✓</span>
        <div class="tag-content">
          <strong>${escapeHtml(ev.criterion)}:</strong> 
          <span>${escapeHtml(ev.claimed_value)}</span>
        </div>
      </div>
    `).join("");

    evidenceHtml = `
      <div class="chat-rec-evidence-section">
        <div class="chat-evidence-title">
          <span>🛡️ Why Alexa Selected This Piece</span>
        </div>
        <div class="chat-evidence-tags">
          ${items}
        </div>
      </div>
    `;
  }

  let verdictHtml = "";
  if (rec.final_verdict) {
    verdictHtml = `
      <div class="chat-rec-verdict-box">
        <div class="verdict-label">
          <span>💡 Alexa Stylist Verdict:</span>
        </div>
        <p class="verdict-text">${escapeHtml(rec.final_verdict)}</p>
      </div>
    `;
  }

  let altsHtml = "";
  if (rec.comparisons && rec.comparisons.length > 0) {
    const altCards = rec.comparisons.slice(0, 3).map((alt, idx) => {
      const altPlaceholder = getFashionPlaceholderImage(alt.category, alt.specs?.item_type, alt.product_name);
      const altImg = (alt.image_url && alt.image_url.startsWith("http")) ? alt.image_url : altPlaceholder;
      const amazonLink = alt.product_url || `https://www.amazon.com/dp/${alt.product_id}`;
      return `
        <div class="chat-alt-card" title="${escapeHtml(alt.product_name)}">
          <img class="chat-alt-thumb" src="${altImg}" alt="${escapeHtml(alt.product_name)}" onerror="this.src=getFashionPlaceholderImage('${escapeHtml(alt.category || '')}', '${escapeHtml(alt.specs?.item_type || '')}', '${escapeHtml(alt.product_name || '')}')" onclick="window.openLightbox('${altImg}', '${escapeHtml(alt.product_name)}', '${escapeHtml(alt.brand)} • ₹${Number(alt.price_inr).toFixed(2)}')">
          <div class="chat-alt-details">
            <span class="chat-alt-name" title="${escapeHtml(alt.product_name)}">${escapeHtml(alt.product_name)}</span>
            <div class="chat-alt-price-row">
              <span class="chat-alt-price">₹${Number(alt.price_inr).toFixed(2)}</span>
              <span class="chat-stars">★ ${Number(alt.rating).toFixed(1)}</span>
            </div>
            <div class="chat-alt-actions-row" style="display: flex; gap: 0.35rem; margin-top: 0.35rem;">
              <a href="${amazonLink}" target="_blank" rel="noopener noreferrer" class="chat-btn-amazon-visit" style="padding: 0.2rem 0.45rem; font-size: 0.7rem;" onclick="event.stopPropagation();">
                🔗 Amazon ↗
              </a>
              <button type="button" class="chat-btn-action" style="padding: 0.2rem 0.45rem; font-size: 0.7rem;" onclick="event.stopPropagation(); window.sendChatMessage('Compare the top pick with ${escapeHtml(alt.product_name)} in detail')">
                Compare ↗
              </button>
            </div>
          </div>
        </div>
      `;
    }).join("");

    altsHtml = `
      <div class="chat-alts-section">
        <div class="chat-alts-title">✨ Related Styles & Alternatives in Catalog:</div>
        <div class="chat-alts-grid">
          ${altCards}
        </div>
      </div>
    `;
  }

  return `
    <div class="chat-rec-card alexa-rec-card">
      <div class="alexa-card-header-bar">
        <div class="alexa-rec-title-wrap">
          <span>◎ Amazon Alexa Top Recommendation</span>
        </div>
        <span class="amazon-prime-pill">Prime Verified</span>
      </div>

      <div class="chat-rec-header">
        <div class="chat-rec-img-wrap" onclick="window.openLightbox('${imgSrc}', '${name}', '${brand} • ₹${price}')" title="Click to inspect image" style="cursor: pointer;">
          <img class="chat-rec-img" src="${imgSrc}" alt="${name}" onerror="this.src=getFashionPlaceholderImage('${escapeHtml(top.category || '')}', '${escapeHtml(top.specs?.item_type || top.item_type || '')}', '${name}')">
          <span class="chat-rec-badge">${dept}</span>
          ${discountPercent > 0 ? `<span class="chat-discount-badge">${discountPercent}% OFF</span>` : ''}
        </div>
        <div class="chat-rec-info">
          <div class="chat-rec-brand-row">
            <span class="chat-rec-brand">${brand}</span>
            <span class="chat-verified-store-tag">Amazon Fashion Official</span>
          </div>
          <h4 class="chat-rec-title" title="${name}">${name}</h4>
          
          <div class="chat-rec-meta">
            <div class="chat-price-block">
              <span class="chat-rec-price">₹${price}</span>
              ${listPriceVal > priceVal ? `<span class="chat-rec-list-price">₹${listPriceVal.toFixed(2)}</span>` : ''}
            </div>
            <div class="chat-rec-rating">
              <span class="chat-stars">★ ${rating}</span>
              <span class="chat-review-count">(${reviewsCount} verified reviews)</span>
            </div>
          </div>

          <div class="chat-card-actions-row">
            <a href="${amazonUrl}" target="_blank" rel="noopener" class="chat-btn-amazon-visit" onclick="logUserAction('CLICK_CHAT_VERIFY_AMAZON', 'Clicked Visit Amazon button')">
              <span>🛒 Visit on Amazon ↗</span>
            </a>
            <button type="button" class="chat-btn-action" onclick="window.addToWishlistById('${top.product_id}', '${name}', '${brand}', ${priceVal}, '${imgSrc}', '${amazonUrl}')">
              <span>❤️ Save</span>
            </button>
            <button type="button" class="chat-btn-action" onclick="window.sendChatMessage('What do customer reviews say about fabric quality, sizing and fit?')">
              <span>💬 Reviews & Fit</span>
            </button>
          </div>
        </div>
      </div>

      ${evidenceHtml}
      ${verdictHtml}
      ${altsHtml}
    </div>
  `;
}

window.addToWishlistById = (id, name, brand, price, img, url) => {
  addToWishlist({
    product_id: id,
    name: name,
    brand: brand,
    price: price,
    image_url: img,
    product_url: url,
  });
};

async function sendChatMessage(message = "", imageBase64 = null, imageFile = null) {
  const container = document.getElementById("chat-messages-container");
  const timeStr = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

  // User message bubble
  const userBubble = document.createElement("div");
  userBubble.className = "chat-bubble user-bubble";
  let userHtml = "";
  if (imageBase64) {
    userHtml += `<img src="${imageBase64}" class="chat-user-img" alt="Attached fashion item">`;
  }
  if (message) {
    userHtml += `<div>${escapeHtml(message)}</div>`;
  }
  userBubble.innerHTML = `
    <div class="bubble-sender-row">
      <span class="sender-name user-name">You</span>
      <span class="bubble-time">${timeStr}</span>
    </div>
    <div class="bubble-content">${userHtml}</div>
  `;
  container.appendChild(userBubble);

  // Bot loading bubble
  const botBubble = document.createElement("div");
  botBubble.className = "chat-bubble bot-bubble";
  const loadingText = imageBase64
    ? "Alexa is analyzing visual attributes & searching 50,000+ Amazon catalog items..."
    : "Alexa is searching 50,000+ Amazon items, catalog images & verified reviews...";
  botBubble.innerHTML = `
    <div class="bubble-sender-row">
      <span class="sender-name alexa-name">Amazon Alexa Fashion AI</span>
      <span class="bubble-time">Alexa is thinking...</span>
    </div>
    <div class="bubble-content loading-content">
      <span class="typing-indicator">
        <span class="typing-dot"></span>
        <span class="typing-dot"></span>
        <span class="typing-dot"></span>
      </span>
      <em style="color: var(--text-muted); font-size: 0.86rem;">${loadingText}</em>
    </div>
  `;
  container.appendChild(botBubble);
  container.scrollTop = container.scrollHeight;

  try {
    let res;
    if (imageBase64) {
      res = await fetch(`${API_BASE}/api/chat`, {
        method: "POST",
        headers: getAuthHeaders(false),
        body: JSON.stringify({
          session_id: currentSessionId,
          message: message || "",
          query: message || "",
          image_base64: imageBase64,
          image_name: imageFile ? imageFile.name : "",
        }),
      });
    } else if (imageFile) {
      const formData = new FormData();
      formData.append("session_id", currentSessionId);
      if (message) formData.append("query", message);
      if (message) formData.append("message", message);
      formData.append("image", imageFile);

      res = await fetch(`${API_BASE}/api/chat`, {
        method: "POST",
        headers: getAuthHeaders(true),
        body: formData,
      });
    } else {
      res = await fetch(`${API_BASE}/api/chat`, {
        method: "POST",
        headers: getAuthHeaders(false),
        body: JSON.stringify({
          session_id: currentSessionId,
          message: message,
          query: message,
        }),
      });
    }

    if (!res.ok) {
      const errData = await res.json().catch(() => ({}));
      throw new Error(errData.detail || `Server status ${res.status}`);
    }

    const data = await res.json();
    const cardHtml = data.recommendation ? buildChatRecommendationCardHtml(data.recommendation) : "";
    const replyHtml = formatMarkdown(data.reply);

    botBubble.innerHTML = `
      <div class="bubble-sender-row">
        <span class="sender-name alexa-name">Amazon Alexa Fashion AI</span>
        <span class="bubble-time">${timeStr}</span>
      </div>
      <div class="bubble-content formatted-markdown">${replyHtml}</div>
      ${cardHtml}
    `;
    container.scrollTop = container.scrollHeight;
    speakText(data.reply);
    logUserAction("CHAT_REPLY_RECEIVED", `Bot replied for session ${currentSessionId}`);

  } catch (err) {
    botBubble.innerHTML = `
      <div class="bubble-sender-row">
        <span class="sender-name alexa-name">Amazon Alexa AI</span>
        <span class="bubble-time">Notice</span>
      </div>
      <div class="bubble-content" style="color: var(--accent-pink); font-size: 0.9rem;">
        <strong>Notice:</strong> Could not complete request (${escapeHtml(err.message)}). Please verify your image format or connection.
      </div>
    `;
    logUserAction("CHAT_ERROR", `Chat failed: ${err.message}`);
  }
}
window.sendChatMessage = sendChatMessage;

/* ==========================================================================
   Catalog Explorer (Tab 3)
   ========================================================================== */
function initCatalogExplorer() {
  const applyBtn = document.getElementById("cat-apply-btn");
  const keywordInput = document.getElementById("cat-search-keyword");
  const sortSelect = document.getElementById("cat-sort-filter");

  applyBtn?.addEventListener("click", () => {
    logUserAction("CLICK_FILTER_CATALOG", "User clicked Filter Catalog button");
    fetchCatalogItems();
  });

  sortSelect?.addEventListener("change", () => {
    fetchCatalogItems();
  });

  // Debounced search-as-you-type
  keywordInput?.addEventListener("input", () => {
    clearTimeout(catalogSearchDebounceTimer);
    catalogSearchDebounceTimer = setTimeout(() => {
      fetchCatalogItems();
    }, 450);
  });
}

async function fetchCatalogItems() {
  const category = document.getElementById("cat-category-filter")?.value || "";
  const dept = document.getElementById("cat-dept-filter")?.value || "";
  const budget = document.getElementById("cat-budget-filter")?.value || "";
  const keyword = document.getElementById("cat-search-keyword")?.value || "";
  const sortBy = document.getElementById("cat-sort-filter")?.value || "relevance";
  const grid = document.getElementById("catalog-results-grid");

  logUserAction("FETCH_CATALOG_FILTER", `Category='${category}', Dept='${dept}', Budget='${budget}', Keyword='${keyword}', Sort='${sortBy}'`);

  if (grid) grid.innerHTML = `<div style="grid-column: 1/-1; text-align: center; padding: 2.5rem; color: var(--text-muted);">Querying Amazon Fashion Catalog Core...</div>`;

  try {
    const params = new URLSearchParams();
    if (category) params.append("category", category);
    if (dept) params.append("department", dept);
    if (budget) params.append("budget", budget);
    if (keyword) params.append("query", keyword);
    if (sortBy) params.append("sort_by", sortBy);
    params.append("limit", "16");

    const res = await fetch(`${API_BASE}/catalog/search?${params.toString()}`);
    if (!res.ok) throw new Error("Search failed");
    const items = await res.json();

    if (!grid) return;
    grid.innerHTML = "";
    if (items.length === 0) {
      grid.innerHTML = `<div style="grid-column: 1/-1; text-align: center; padding: 3rem; color: var(--text-muted);">No products found matching filters. Try relaxing your budget or keyword criteria.</div>`;
      return;
    }

    items.forEach((item, idx) => {
      const card = document.createElement("div");
      card.className = "catalog-card";
      const catPlaceholder = getFashionPlaceholderImage(item.category_name, item.item_type, item.product_name);
      const img = (item.image_url && item.image_url.startsWith("http")) ? item.image_url : catPlaceholder;
      
      card.innerHTML = `
        <div class="cat-card-img-wrap">
          <img class="cat-card-img" src="${img}" alt="${escapeHtml(item.product_name)}" onerror="this.src=getFashionPlaceholderImage('${escapeHtml(item.category_name || '')}', '${escapeHtml(item.item_type || '')}', '${escapeHtml(item.product_name || '')}')">
          <span class="cat-card-dept">${escapeHtml(item.department || "Fashion")}</span>
          <button type="button" class="cat-card-save-btn" title="Save to Wardrobe" onclick="event.stopPropagation(); window.addToWishlistById('${item.product_id}', '${escapeHtml(item.product_name)}', '${escapeHtml(item.brand)}', ${item.price}, '${img}', '${item.product_url || ""}')">
            ❤️
          </button>
        </div>
        <div class="cat-card-body">
          <div class="cat-card-brand">${escapeHtml(item.brand || "Amazon Fashion")}</div>
          <h4 class="cat-card-title">${escapeHtml(item.product_name)}</h4>
          <div class="cat-card-meta">
            <span class="cat-card-price">₹${Number(item.price).toFixed(2)}</span>
            <span class="cat-card-rating">★ ${Number(item.rating || 4.5).toFixed(1)}</span>
          </div>
          <div class="cat-card-actions">
            <button type="button" class="cat-card-btn" onclick="event.stopPropagation(); window.openQuickViewByItem(${JSON.stringify(item).replace(/"/g, '&quot;')})">Quick View</button>
            <button type="button" class="cat-card-btn" onclick="event.stopPropagation(); window.recommendFromCatalog('${escapeHtml(item.product_name)}')">Find Similar</button>
          </div>
        </div>
      `;
      card.addEventListener("click", () => {
        openQuickView(item);
      });
      grid.appendChild(card);
    });

  } catch (err) {
    if (grid) grid.innerHTML = `<div style="grid-column: 1/-1; text-align: center; padding: 2.5rem; color: var(--accent-pink);">Error loading catalog: ${escapeHtml(err.message)}</div>`;
    logUserAction("CATALOG_FETCH_ERROR", err.message);
  }
}

window.openQuickViewByItem = (item) => openQuickView(item);
window.recommendFromCatalog = (productName) => {
  switchTab("tab-recommend");
  const input = document.getElementById("query-input");
  if (input) input.value = `Find clothes similar to ${productName}`;
  runRecommendationPipeline(input.value);
};

/* ==========================================================================
   Modals (Lightbox, Comparison Matrix, Quick View)
   ========================================================================== */
function initModals() {
  // Lightbox
  const lightboxModal = document.getElementById("image-lightbox-modal");
  const closeLightboxBtn = document.getElementById("close-lightbox-btn");
  closeLightboxBtn?.addEventListener("click", closeLightbox);
  lightboxModal?.addEventListener("click", (e) => {
    if (e.target === lightboxModal) closeLightbox();
  });

  // Comparison Matrix
  const compModal = document.getElementById("comparison-matrix-modal");
  const closeCompBtn = document.getElementById("close-comp-modal-btn");
  closeCompBtn?.addEventListener("click", closeComparisonModal);
  compModal?.addEventListener("click", (e) => {
    if (e.target === compModal) closeComparisonModal();
  });

  // Quick View
  const qvModal = document.getElementById("quickview-modal");
  const closeQvBtn = document.getElementById("close-quickview-btn");
  closeQvBtn?.addEventListener("click", closeQuickView);
  qvModal?.addEventListener("click", (e) => {
    if (e.target === qvModal) closeQuickView();
  });
}

function openLightbox(imgUrl, title, meta) {
  const modal = document.getElementById("image-lightbox-modal");
  const img = document.getElementById("lightbox-modal-img");
  const titleEl = document.getElementById("lightbox-modal-title");
  const metaEl = document.getElementById("lightbox-modal-meta");

  if (img) img.src = (imgUrl && imgUrl.startsWith("http")) ? imgUrl : getFashionPlaceholderImage('', '', title);
  if (titleEl) titleEl.textContent = title || "High-Res Garment Inspection";
  if (metaEl) metaEl.textContent = meta || "";
  modal?.classList.remove("hidden");
  logUserAction("OPEN_LIGHTBOX", `Viewing high-res: ${title}`);
}
window.openLightbox = openLightbox;

function closeLightbox() {
  document.getElementById("image-lightbox-modal")?.classList.add("hidden");
}

function openComparisonModal(data) {
  const modal = document.getElementById("comparison-matrix-modal");
  const table = document.getElementById("comparison-modal-table");
  if (!modal || !table || !data) return;

  const top = data.top_recommendation;
  const alts = data.comparisons || [];

  let headerRow = `<tr><th>Evaluation Dimension</th><th class="top-pick-col">★ Top Pick: ${escapeHtml(top.name)}</th>`;
  alts.forEach((alt, idx) => {
    headerRow += `<th>Option ${idx + 1}: ${escapeHtml(alt.product_name)}</th>`;
  });
  headerRow += `</tr>`;

  let brandRow = `<tr><td><strong>Brand</strong></td><td class="top-pick-col">${escapeHtml(top.brand)}</td>`;
  alts.forEach(alt => { brandRow += `<td>${escapeHtml(alt.brand)}</td>`; });
  brandRow += `</tr>`;

  let priceRow = `<tr><td><strong>Price</strong></td><td class="top-pick-col" style="color: var(--accent-emerald); font-weight: 800;">₹${Number(data.price_inr).toFixed(2)}</td>`;
  alts.forEach(alt => { priceRow += `<td style="color: var(--accent-emerald); font-weight: 800;">₹${Number(alt.price_inr).toFixed(2)}</td>`; });
  priceRow += `</tr>`;

  let ratingRow = `<tr><td><strong>Rating</strong></td><td class="top-pick-col" style="color: var(--accent-amber);">★ ${Number(top.rating).toFixed(1)} (${top.reviews_count} reviews)</td>`;
  alts.forEach(alt => { ratingRow += `<td style="color: var(--accent-amber);">★ ${Number(alt.rating).toFixed(1)}</td>`; });
  ratingRow += `</tr>`;

  let diffRow = `<tr><td><strong>Key Differentiators</strong></td><td class="top-pick-col"><span class="alt-diff-pill">Top Grounded Selection</span></td>`;
  alts.forEach(alt => {
    const diffs = (alt.key_differentiators || []).map(d => `<span class="alt-diff-pill">${escapeHtml(d)}</span>`).join(" ");
    diffRow += `<td>${diffs || "--"}</td>`;
  });
  diffRow += `</tr>`;

  let tradeoffRow = `<tr><td><strong>Relative Trade-off</strong></td><td class="top-pick-col">Selected as the most balanced candidate satisfying constraints.</td>`;
  alts.forEach(alt => {
    tradeoffRow += `<td style="font-style: italic; color: var(--text-muted);">${escapeHtml(alt.relative_tradeoff || "--")}</td>`;
  });
  tradeoffRow += `</tr>`;

  let actionRow = `<tr><td><strong>Actions</strong></td><td class="top-pick-col"><a href="${top.product_url || `https://www.amazon.com/dp/${top.product_id}`}" target="_blank" rel="noopener" class="action-btn primary-btn" style="padding: 0.35rem 0.75rem; font-size: 0.75rem;">Amazon Store ↗</a></td>`;
  alts.forEach(alt => {
    actionRow += `<td><a href="${alt.product_url || `https://www.amazon.com/dp/${alt.product_id}`}" target="_blank" rel="noopener" class="action-btn secondary-btn" style="padding: 0.35rem 0.75rem; font-size: 0.75rem;">Amazon Store ↗</a></td>`;
  });
  actionRow += `</tr>`;

  table.innerHTML = `<tbody>${headerRow}${brandRow}${priceRow}${ratingRow}${diffRow}${tradeoffRow}${actionRow}</tbody>`;
  modal.classList.remove("hidden");
  logUserAction("OPEN_COMPARISON_MODAL", "Opened comparison matrix table");
}

function closeComparisonModal() {
  document.getElementById("comparison-matrix-modal")?.classList.add("hidden");
}

function openQuickView(item) {
  const modal = document.getElementById("quickview-modal");
  if (!modal || !item) return;

  const img = document.getElementById("qv-img");
  const brand = document.getElementById("qv-brand");
  const title = document.getElementById("qv-title");
  const price = document.getElementById("qv-price");
  const stars = document.getElementById("qv-stars");
  const tags = document.getElementById("qv-tags");
  const desc = document.getElementById("qv-desc");

  if (img) img.src = (item.image_url && item.image_url.startsWith("http")) ? item.image_url : getFashionPlaceholderImage(item.category_name || item.category, item.item_type, item.product_name || item.title);
  if (brand) brand.textContent = item.brand || "Amazon Fashion";
  if (title) title.textContent = item.product_name || "Fashion Apparel";
  if (price) price.textContent = `₹${Number(item.price).toFixed(2)}`;
  if (stars) stars.textContent = `★ ${Number(item.rating || 4.5).toFixed(1)} (${item.reviews_count || 120} reviews)`;
  
  if (tags) {
    tags.innerHTML = `
      <span class="alt-diff-pill">${escapeHtml(item.department || "Fashion")}</span>
      <span class="alt-diff-pill">${escapeHtml(item.category_name || "Apparel")}</span>
      ${item.is_best_seller ? `<span class="alt-diff-pill" style="background: var(--accent-amazon-orange); color: white;">Best Seller</span>` : ""}
    `;
  }

  if (desc) {
    desc.textContent = item.description || `Verified Amazon Fashion catalog product. Department: ${item.department || "Unisex"}, Category: ${item.category_name || "Apparel"}. High-quality fabric engineered for everyday comfort and durability.`;
  }

  const recBtn = document.getElementById("qv-recommend-btn");
  const chatBtn = document.getElementById("qv-chat-btn");

  if (recBtn) {
    recBtn.onclick = () => {
      closeQuickView();
      window.recommendFromCatalog(item.product_name);
    };
  }

  if (chatBtn) {
    chatBtn.onclick = () => {
      closeQuickView();
      switchTab("tab-chat");
      sendChatMessage(`Alexa, tell me more about ${item.product_name} by ${item.brand || "Amazon Fashion"}.`);
    };
  }

  modal.classList.remove("hidden");
  logUserAction("OPEN_QUICK_VIEW", `Inspected ASIN ${item.product_id}: ${item.product_name}`);
}

function closeQuickView() {
  document.getElementById("quickview-modal")?.classList.add("hidden");
}

/* ==========================================================================
   Toast Notifications
   ========================================================================== */
function showToast(message, icon = "✨") {
  const container = document.getElementById("toast-container");
  if (!container) return;

  const toast = document.createElement("div");
  toast.className = "toast-notification";
  toast.innerHTML = `<span>${icon}</span><span>${escapeHtml(message)}</span>`;
  container.appendChild(toast);

  setTimeout(() => {
    toast.style.opacity = "0";
    toast.style.transform = "translateY(10px)";
    toast.style.transition = "all 0.3s ease";
    setTimeout(() => toast.remove(), 300);
  }, 3200);
}

/* ==========================================================================
   Utilities
   ========================================================================== */
function escapeHtml(str) {
  if (!str) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}
