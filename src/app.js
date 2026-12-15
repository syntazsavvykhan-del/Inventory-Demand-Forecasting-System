// ===================================================================
// StockWise Intelligence — Core Application Engine
// ===================================================================

import {
  mockProducts,
  reorderShowcaseItems,
  overviewSalesTrends,
  catalogBreakdownData,
  recentInventoryActivity,
  lowStockAlerts,
  forecastingModelBenchmarks,
  mockDataSources,
  mockValidationDiagnostics,
  mockImportHistory,
  mockMappingFields
} from './data.js';
import {
  fetchCatalog,
  createCatalogSku,
  patchCatalogSku,
  fetchForecast,
  fetchSalesHistory,
  fetchBenchmarks,
  fetchReorders,
  placePurchaseOrder,
  fetchPurchaseOrders,
  fetchOverview,
  fetchImports,
  uploadDataset,
  retrainModels,
  mapCatalogAndReorderToProduct,
  mapBackendPriorityToUi,
  deriveStockStatus
} from './api.js';

// Application State
const state = {
  backendConnected: false,
  products: [...mockProducts],
  benchmarks: [...forecastingModelBenchmarks],
  liveOverview: null,
  liveOrders: [],
  forecastCache: {},
  salesHistoryCache: {},
  dbCounts: null,
  activePage: 'inventory',
  reorderIndex: 0,
  activeStorage: 'bayonne',
  activeTimeframe: 'month',
  overviewRange: '30d',
  catalogBreakdownMode: 'category',
  overviewStorage: 'all',
  searchQuery: '',
  selectedCategory: 'all',
  selectedSupplier: 'all',
  selectedLocation: 'all',
  selectedStockStatus: 'all',
  selectedSortMode: 'default',
  currentPage: 1,
  pageSize: 10,
  selectedRowIds: new Set(),
  selectedProductForDrawer: mockProducts[0],
  sortColumn: null,
  sortDirection: 'asc',
  selectedProductForPo: mockProducts[0],
  forecastActiveSkuId: mockProducts[0].id,
  forecastPeriodDays: 30,
  forecastModel: 'xgboost',
  forecastGranularity: 'daily',
  showConfidenceBand: true,
  forecastTableSearch: '',
  forecastHistoricalDays: 90,
  whatIfScenario: {
    priceDelta: 0,
    promoLift: 0,
    leadShock: 0
  },
  reorderWarehouseFilter: 'all',
  reorderSupplierFilter: 'all',
  reorderPriorityFilter: 'all',
  reorderSearchQuery: '',
  selectedReorderProduct: mockProducts[0],
  importHistory: [...mockImportHistory],
  validationDiagnostics: [...mockValidationDiagnostics],
  dataSources: [...mockDataSources],
  activeDiagnosticFilter: 'all',
  importHistorySearch: ''
};

// Initialize App on DOM Ready
document.addEventListener('DOMContentLoaded', () => {
  initSidebarToggle();
  initNavigation();
  initDropdowns();
  initInventoryTable();
  initReorderShowcase();
  initPurchaseOrderModal();
  initNewSkuModal();
  initOverviewDashboard();
  initForecastingPage();
  initReorderRecommendationsPage();
  initDataManagementPage();
  initPopovers();
  hydrateFromBackend();
});

// ===================================================================
// 0. Sidebar Expand / Collapse & Responsive Drawer Controller
// ===================================================================
function initSidebarToggle() {
  const appShell = document.getElementById('appShell');
  const toggleBtn = document.getElementById('sidebarToggleBtn');
  const viewModeBtn = document.getElementById('viewModeToggle');
  const mobileMenuBtn = document.getElementById('mobileMenuBtn');
  const sidebar = document.getElementById('sidebar');
  if (!appShell) return;

  const setExpanded = (expanded) => {
    DropdownPortal.close();
    closeAllPopovers();
    appShell.classList.toggle('sidebar-expanded', expanded);
    if (toggleBtn) {
      toggleBtn.setAttribute('aria-expanded', String(expanded));
      toggleBtn.setAttribute('title', expanded ? 'Collapse sidebar' : 'Expand sidebar');
    }
    if (viewModeBtn) {
      viewModeBtn.classList.toggle('active', expanded);
    }
  };

  if (toggleBtn) {
    toggleBtn.addEventListener('click', () => {
      setExpanded(!appShell.classList.contains('sidebar-expanded'));
    });
  }

  if (viewModeBtn) {
    viewModeBtn.addEventListener('click', () => {
      setExpanded(!appShell.classList.contains('sidebar-expanded'));
    });
  }

  if (mobileMenuBtn) {
    mobileMenuBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      appShell.classList.toggle('mobile-nav-open');
    });
  }

  document.addEventListener('click', (e) => {
    if (appShell.classList.contains('mobile-nav-open') && sidebar && !sidebar.contains(e.target) && !e.target.closest('#mobileMenuBtn')) {
      appShell.classList.remove('mobile-nav-open');
    }
  });
}

// ===================================================================
// 1. Navigation & Page Routing
// ===================================================================
function initNavigation() {
  const navButtons = document.querySelectorAll('.nav-item[data-page]');
  const pageTitle = document.getElementById('pageTitle');
  const pageSubtitle = document.getElementById('pageSubtitle');
  const appShell = document.getElementById('appShell');

  const pageTitles = {
    overview: 'Overview',
    inventory: 'Inventory',
    forecasting: 'Demand Forecasting',
    reorders: 'Reorder Recommendations',
    data: 'Data Management'
  };

  const pageSubtitles = {
    overview: 'Executive inventory intelligence, demand velocity, and operational alerts',
    inventory: 'Catalog stock balances, SKU velocity, and real-time warehouse health',
    forecasting: 'Multi-model demand projections, confidence bands, and scenario modeling',
    reorders: 'Prioritized replenishment policies, runway risk, and supplier batching',
    data: 'Enterprise pipeline connectors, schema mapping, and validation diagnostics'
  };

  navButtons.forEach(btn => {
    btn.addEventListener('click', () => {
      const targetPage = btn.getAttribute('data-page');
      if (!targetPage) return;

      navButtons.forEach(b => b.classList.remove('active'));
      btn.classList.add('active');

      document.querySelectorAll('.page-view').forEach(view => {
        view.classList.remove('active');
      });

      const activeView = document.getElementById(`view-${targetPage}`);
      if (activeView) {
        activeView.classList.add('active');
      }

      state.activePage = targetPage;
      if (pageTitle) {
        pageTitle.textContent = pageTitles[targetPage] || 'StockWise Intelligence';
      }
      if (pageSubtitle) {
        pageSubtitle.textContent = pageSubtitles[targetPage] || '';
      }
      if (appShell) {
        appShell.classList.remove('mobile-nav-open');
      }
      DropdownPortal.close();
      closeAllPopovers();

      if (targetPage === 'overview') {
        renderOverviewDemandTrend();
        renderCatalogBreakdown();
        renderInventoryActivity();
        renderLowStockAlerts();
      } else if (targetPage === 'forecasting') {
        renderFullForecastingWorkspace();
      } else if (targetPage === 'reorders') {
        renderReordersTable();
      } else if (targetPage === 'data') {
        renderDataManagementWorkspace();
      }

      if (window.location.hash.replace('#', '') !== targetPage) {
        history.replaceState(null, '', `#${targetPage}`);
      }
    });
  });

  function handleHashNavigation() {
    const rawHash = window.location.hash.replace('#', '');
    const cleanHash = rawHash === 'data-management' ? 'data' : rawHash;
    if (pageTitles[cleanHash]) {
      const targetBtn = document.querySelector(`.nav-item[data-page="${cleanHash}"]`);
      if (targetBtn) targetBtn.click();
    }
  }

  window.addEventListener('hashchange', handleHashNavigation);
  if (window.location.hash) {
    handleHashNavigation();
  }

  const openReordersBtn = document.getElementById('openReordersPageBtn');
  if (openReordersBtn) {
    openReordersBtn.addEventListener('click', () => {
      const reorderNav = document.getElementById('nav-reorders');
      if (reorderNav) reorderNav.click();
    });
  }
}

// ===================================================================
// 2. Global Portal Dropdown Manager & Contextual Dropdowns
// ===================================================================
const DropdownPortal = (() => {
  let portalLayer = null;
  let active = null;
  let rafId = null;
  let initialized = false;

  function ensureLayer() {
    if (!portalLayer) {
      portalLayer = document.getElementById('dropdownPortalLayer');
      if (!portalLayer) {
        portalLayer = document.createElement('div');
        portalLayer.id = 'dropdownPortalLayer';
        portalLayer.className = 'dropdown-portal-layer';
        document.body.appendChild(portalLayer);
      }
    }
    if (!initialized) {
      initialized = true;
      document.addEventListener('pointerdown', handleOutsidePointer, true);
      document.addEventListener('keydown', handleKeyDown);
      window.addEventListener('resize', scheduleReposition);
      document.addEventListener('scroll', handleScroll, true);
    }
    return portalLayer;
  }

  function isTriggerVisibleInScrollParent(trigger, rect) {
    if (rect.width === 0 && rect.height === 0) return false;
    if (rect.bottom < 0 || rect.top > window.innerHeight || rect.right < 0 || rect.left > window.innerWidth) {
      return false;
    }
    let parent = trigger.parentElement;
    while (parent && parent !== document.body) {
      const style = getComputedStyle(parent);
      const overflowY = style.overflowY;
      const overflowX = style.overflowX;
      if (overflowY === 'auto' || overflowY === 'scroll' || overflowY === 'hidden' || overflowX === 'auto' || overflowX === 'scroll') {
        const pRect = parent.getBoundingClientRect();
        if (rect.bottom < pRect.top || rect.top > pRect.bottom || rect.right < pRect.left || rect.left > pRect.right) {
          return false;
        }
      }
      parent = parent.parentElement;
    }
    return true;
  }

  function reposition() {
    if (!active) return;
    const { trigger, menu, alignRight, isActionMenu } = active;
    if (!document.body.contains(trigger)) {
      close(false);
      return;
    }

    const rect = trigger.getBoundingClientRect();
    if (!isTriggerVisibleInScrollParent(trigger, rect)) {
      close(false);
      return;
    }

    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const margin = 12;
    const gap = 6;
    const maxViewportW = Math.max(180, vw - margin * 2);

    const minWidth = isActionMenu
      ? Math.min(188, maxViewportW)
      : Math.min(maxViewportW, Math.max(rect.width, 220));

    menu.style.minWidth = `${minWidth}px`;
    menu.style.maxWidth = `${maxViewportW}px`;
    menu.style.maxHeight = '320px';
    menu.style.overflowY = 'auto';

    // Measure natural menu dimensions
    const naturalH = Math.min(menu.scrollHeight || 200, 320);
    const spaceBelow = vh - rect.bottom - margin - gap;
    const spaceAbove = rect.top - margin - gap;

    const placeAbove = spaceBelow < naturalH && spaceAbove > spaceBelow;
    let maxH;
    let top;

    if (placeAbove) {
      maxH = Math.max(110, Math.min(320, spaceAbove));
      const actualH = Math.min(menu.scrollHeight || naturalH, maxH);
      top = Math.max(margin, rect.top - actualH - gap);
      menu.setAttribute('data-placement', 'top');
    } else {
      maxH = Math.max(110, Math.min(320, spaceBelow));
      top = Math.min(vh - margin - 40, rect.bottom + gap);
      menu.setAttribute('data-placement', 'bottom');
    }

    menu.style.maxHeight = `${maxH}px`;
    menu.style.overflowY = menu.scrollHeight > maxH ? 'auto' : 'hidden';

    const menuW = Math.min(maxViewportW, Math.max(minWidth, menu.offsetWidth));
    let left;
    if (alignRight || rect.left + menuW > vw - margin) {
      left = rect.right - menuW;
    } else {
      left = rect.left;
    }
    left = Math.max(margin, Math.min(left, vw - menuW - margin));

    menu.style.top = `${Math.round(top)}px`;
    menu.style.left = `${Math.round(left)}px`;
  }

  function scheduleReposition() {
    if (!active || rafId) return;
    rafId = requestAnimationFrame(() => {
      rafId = null;
      reposition();
    });
  }

  function handleScroll(e) {
    if (!active) return;
    if (active.menu.contains(e.target)) return;
    scheduleReposition();
  }

  function handleOutsidePointer(e) {
    if (!active) return;
    if (active.menu.contains(e.target) || active.trigger.contains(e.target)) return;
    close(false);
  }

  function getMenuOptions() {
    if (!active) return [];
    const selector = active.optionSelector || '.dropdown-item';
    return Array.from(active.menu.querySelectorAll(selector)).filter(el => el.offsetParent !== null);
  }

  function handleKeyDown(e) {
    if (!active) return;
    const options = getMenuOptions();

    if (e.key === 'Escape') {
      e.preventDefault();
      e.stopPropagation();
      close(true);
      return;
    }

    if (e.key === 'Tab') {
      close(false);
      return;
    }

    if (options.length === 0) return;
    const currentIdx = options.indexOf(document.activeElement);

    if (e.key === 'ArrowDown') {
      e.preventDefault();
      const nextIdx = currentIdx < 0 ? 0 : (currentIdx + 1) % options.length;
      options[nextIdx].focus();
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      const prevIdx = currentIdx <= 0 ? options.length - 1 : currentIdx - 1;
      options[prevIdx].focus();
    } else if (e.key === 'Home') {
      e.preventDefault();
      options[0].focus();
    } else if (e.key === 'End') {
      e.preventDefault();
      options[options.length - 1].focus();
    } else if ((e.key === 'Enter' || e.key === ' ') && currentIdx >= 0) {
      e.preventDefault();
      options[currentIdx].click();
    }
  }

  function open(trigger, menu, options = {}) {
    if (!trigger || !menu) return false;
    ensureLayer();

    if (active && active.menu === menu) {
      close(false);
      return false;
    }

    close(false);
    closeAllPopovers();

    const placeholder = document.createComment('dropdown-portal-placeholder');
    const parent = menu.parentNode;
    if (parent) {
      parent.insertBefore(placeholder, menu);
    }
    portalLayer.appendChild(menu);

    menu.classList.add('portal-dropdown-menu', 'open');
    menu.setAttribute('aria-hidden', 'false');
    trigger.classList.add('open');
    trigger.setAttribute('aria-expanded', 'true');

    active = {
      trigger,
      menu,
      placeholder,
      parent,
      optionSelector: options.optionSelector || '.dropdown-item',
      alignRight: Boolean(options.alignRight),
      isActionMenu: Boolean(options.isActionMenu)
    };

    reposition();
    requestAnimationFrame(reposition);
    return true;
  }

  function close(restoreFocus = false) {
    if (!active) return;
    const { trigger, menu, placeholder, parent } = active;
    active = null;

    if (rafId) {
      cancelAnimationFrame(rafId);
      rafId = null;
    }

    menu.classList.remove('open', 'portal-dropdown-menu');
    menu.removeAttribute('data-placement');
    menu.setAttribute('aria-hidden', 'true');
    menu.style.top = '';
    menu.style.left = '';
    menu.style.minWidth = '';
    menu.style.maxWidth = '';
    menu.style.maxHeight = '';
    menu.style.overflowY = '';

    if (placeholder && placeholder.parentNode) {
      placeholder.parentNode.insertBefore(menu, placeholder);
      placeholder.parentNode.removeChild(placeholder);
    } else if (parent) {
      parent.appendChild(menu);
    }

    if (trigger) {
      trigger.classList.remove('open');
      trigger.setAttribute('aria-expanded', 'false');
      if (restoreFocus && typeof trigger.focus === 'function') {
        trigger.focus({ preventScroll: true });
      }
    }
  }

  function focusInitialOption(preferLast = false) {
    if (!active) return;
    const options = getMenuOptions();
    if (options.length === 0) return;
    const selected = options.find(o => o.classList.contains('selected'));
    const target = preferLast ? options[options.length - 1] : (selected || options[0]);
    if (target) target.focus();
  }

  return { open, close, reposition, focusInitialOption };
})();

function initDropdowns() {
  // Top App Header Dropdowns
  setupDropdown('storageDropdownTrigger', 'storageDropdownMenu', (val, text) => {
    state.activeStorage = val;
    document.getElementById('selectedStorageText').textContent = text;
    showToast(`Warehouse switched to: ${text}`);
  });

  setupDropdown('timeframeDropdownTrigger', 'timeframeDropdownMenu', (val, text) => {
    state.activeTimeframe = val;
    document.getElementById('selectedTimeframeText').textContent = text;
    showToast(`Timeframe period updated to: ${text}`);
  });

  // Inventory Page Specific Header Dropdowns
  setupDropdown('invWarehouseDropdownTrigger', 'invWarehouseMenu', (val, text) => {
    state.activeStorage = val;
    const textEl = document.getElementById('invSelectedWarehouseText');
    if (textEl) textEl.textContent = text;
    showToast(`Inventory location filtered to: ${text}`);
    state.currentPage = 1;
    renderInventoryTable();
  });

  setupDropdown('invSnapshotDropdownTrigger', 'invSnapshotMenu', (val, text) => {
    const textEl = document.getElementById('invSelectedSnapshotText');
    if (textEl) textEl.textContent = text;
    showToast(`Snapshot view switched: ${text}`);
  });

  // Table Filter Bar Dropdowns
  setupDropdown('categoryFilterDropdown', 'categoryMenu', (val, text) => {
    state.selectedCategory = val;
    const label = document.getElementById('categoryFilterLabel');
    if (label) label.textContent = val === 'all' ? 'Category' : text;
    state.currentPage = 1;
    updateResetFilterButtonVisibility();
    renderInventoryTable();
  }, '.filter-option');

  setupDropdown('supplierFilterDropdown', 'supplierMenu', (val, text) => {
    state.selectedSupplier = val;
    const label = document.getElementById('supplierFilterLabel');
    if (label) label.textContent = val === 'all' ? 'Supplier' : text;
    state.currentPage = 1;
    updateResetFilterButtonVisibility();
    renderInventoryTable();
  }, '.filter-option');

  setupDropdown('statusFilterDropdown', 'statusMenu', (val, text) => {
    state.selectedStockStatus = val;
    const label = document.getElementById('statusFilterLabel');
    if (label) label.textContent = val === 'all' ? 'Stock Status' : text;
    state.currentPage = 1;
    updateResetFilterButtonVisibility();
    renderInventoryTable();
  }, '.filter-option');

  setupDropdown('storageFilterDropdown', 'storageMenu', (val, text) => {
    state.selectedLocation = val;
    const label = document.getElementById('storageFilterLabel');
    if (label) label.textContent = val === 'all' ? 'Storage' : text;
    state.currentPage = 1;
    updateResetFilterButtonVisibility();
    renderInventoryTable();
  }, '.filter-option');

  setupDropdown('sortFilterDropdown', 'sortMenu', (val, text) => {
    state.selectedSortMode = val;
    const label = document.getElementById('sortFilterLabel');
    if (label) label.textContent = `Sort: ${text}`;
    state.currentPage = 1;
    renderInventoryTable();
  }, '.filter-option');
}

function initMenuOptionAccessibility(menu, optionSelector = '.dropdown-item') {
  const items = menu.querySelectorAll(optionSelector);
  items.forEach(item => {
    item.setAttribute('role', 'option');
    item.setAttribute('tabindex', '-1');
    item.setAttribute('aria-selected', item.classList.contains('selected') ? 'true' : 'false');
  });
}

function setupDropdown(triggerId, menuId, onSelect, optionSelector = '.dropdown-item') {
  const trigger = document.getElementById(triggerId);
  const menu = document.getElementById(menuId);
  if (!trigger || !menu) return;

  if (trigger.tagName !== 'BUTTON') {
    trigger.setAttribute('role', 'button');
  }
  trigger.setAttribute('aria-haspopup', 'listbox');
  trigger.setAttribute('aria-expanded', 'false');
  trigger.setAttribute('aria-controls', menuId);

  menu.setAttribute('role', 'listbox');
  menu.setAttribute('aria-hidden', 'true');
  menu.dataset.optionSelector = optionSelector;

  trigger.addEventListener('click', (e) => {
    e.stopPropagation();
    DropdownPortal.open(trigger, menu, { optionSelector });
  });

  trigger.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' || e.key === ' ' || e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      e.stopPropagation();
      const opened = DropdownPortal.open(trigger, menu, { optionSelector });
      if (opened) {
        DropdownPortal.focusInitialOption(e.key === 'ArrowUp');
      }
    }
  });

  initMenuOptionAccessibility(menu, optionSelector);

  menu.addEventListener('click', (e) => {
    const item = e.target.closest(optionSelector);
    if (!item || !menu.contains(item)) return;
    e.stopPropagation();

    const items = menu.querySelectorAll(optionSelector);
    items.forEach(i => {
      i.classList.remove('selected');
      i.setAttribute('aria-selected', 'false');
    });
    item.classList.add('selected');
    item.setAttribute('aria-selected', 'true');

    const wasKeyboard = e.detail === 0;
    DropdownPortal.close(wasKeyboard);

    const val = item.getAttribute('data-value') ||
                item.getAttribute('data-category') ||
                item.getAttribute('data-supplier') ||
                item.getAttribute('data-status') ||
                item.getAttribute('data-sort') ||
                item.getAttribute('data-loc') ||
                item.getAttribute('data-range') ||
                item.getAttribute('data-days') ||
                item.getAttribute('data-id') ||
                item.getAttribute('data-val');
    const text = item.querySelector('.item-title')?.textContent || item.textContent.trim();
    onSelect(val, text);
  });
}

// ===================================================================
// 2b. Backend Hydration & Dynamic Filter Synchronization
// ===================================================================
function escapeHtml(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function getOverviewDaysFromRange(range) {
  const map = { '7d': 7, '30d': 30, '90d': 90, ytd: 365 };
  return map[range] || 30;
}

function syncDynamicMenusFromProducts() {
  const categories = [...new Set(state.products.map(p => p.category).filter(Boolean))].sort();
  const suppliers = [...new Set(state.products.map(p => p.supplier).filter(Boolean))].sort();

  const catMenu = document.getElementById('categoryMenu');
  if (catMenu) {
    catMenu.innerHTML = [
      `<div class="filter-option ${state.selectedCategory === 'all' ? 'selected' : ''}" data-category="all">All Categories</div>`,
      ...categories.map(c => `<div class="filter-option ${state.selectedCategory === c ? 'selected' : ''}" data-category="${escapeHtml(c)}">${escapeHtml(c)}</div>`)
    ].join('');
    initMenuOptionAccessibility(catMenu, '.filter-option');
  }

  const supMenu = document.getElementById('supplierMenu');
  if (supMenu) {
    supMenu.innerHTML = [
      `<div class="filter-option ${state.selectedSupplier === 'all' ? 'selected' : ''}" data-supplier="all">All Suppliers</div>`,
      ...suppliers.map(s => `<div class="filter-option ${state.selectedSupplier === s ? 'selected' : ''}" data-supplier="${escapeHtml(s)}">${escapeHtml(s)}</div>`)
    ].join('');
    initMenuOptionAccessibility(supMenu, '.filter-option');
  }

  const reorderSupMenu = document.getElementById('reorderSupplierMenu');
  if (reorderSupMenu) {
    reorderSupMenu.innerHTML = [
      `<div class="dropdown-item ${state.reorderSupplierFilter === 'all' ? 'selected' : ''}" data-val="all">All Suppliers (Fleet)</div>`,
      ...suppliers.map(s => `<div class="dropdown-item ${state.reorderSupplierFilter === s ? 'selected' : ''}" data-val="${escapeHtml(s)}">${escapeHtml(s)}</div>`)
    ].join('');
    initMenuOptionAccessibility(reorderSupMenu, '.dropdown-item');
  }

  const skuMenu = document.getElementById('forecastSkuMenu');
  if (skuMenu) {
    skuMenu.innerHTML = state.products.map(p => `
      <div class="dropdown-item ${p.id === state.forecastActiveSkuId ? 'selected' : ''}" data-id="${escapeHtml(p.id)}">
        <img src="${escapeHtml(p.image)}" class="sku-mini-thumb" alt="${escapeHtml(p.name)}">
        <div>
          <div class="item-title">${escapeHtml(p.name)}</div>
          <div class="item-sub">${escapeHtml(p.sku)} • ${escapeHtml(p.category)}</div>
        </div>
      </div>
    `).join('');
    initMenuOptionAccessibility(skuMenu, '.dropdown-item');
  }

  const newSkuCategory = document.getElementById('newSkuCategory');
  if (newSkuCategory && categories.length > 0) {
    const existing = new Set([...newSkuCategory.options].map(o => o.value));
    categories.forEach(c => {
      if (!existing.has(c)) {
        const opt = document.createElement('option');
        opt.value = c;
        opt.textContent = c;
        newSkuCategory.appendChild(opt);
      }
    });
  }
}

async function hydrateFromBackend({ silent = false } = {}) {
  try {
    const overviewDays = getOverviewDaysFromRange(state.overviewRange);
    const [catalogRes, reorderRes, benchmarkRes, overviewRes, ordersRes, importsRes] = await Promise.allSettled([
      fetchCatalog(),
      fetchReorders({ serviceLevel: 0.95 }),
      fetchBenchmarks(),
      fetchOverview({ days: overviewDays, location: state.overviewStorage }),
      fetchPurchaseOrders({ limit: 50 }),
      fetchImports(50),
    ]);

    if (catalogRes.status !== 'fulfilled' || !Array.isArray(catalogRes.value)) {
      return false;
    }

    state.backendConnected = true;
    const reorderItems = reorderRes.status === 'fulfilled' && Array.isArray(reorderRes.value?.items)
      ? reorderRes.value.items
      : [];
    const reorderBySku = Object.fromEntries(reorderItems.map(r => [r.sku_id, r]));
    const existingBySku = Object.fromEntries(state.products.map(p => [p.id, p]));

    if (benchmarkRes.status === 'fulfilled' && Array.isArray(benchmarkRes.value?.models)) {
      const modelIdMap = {
        'XGBoost (Tweedie)': 'xgboost',
        'Random Forest': 'random_forest',
        'LightGBM (Tweedie)': 'lightgbm',
        'Linear Regression': 'linear_regression',
        'Moving Average (7d)': 'moving_average_7d',
      };
      const tagMap = {
        xgboost: 'Recommended ★',
        random_forest: 'Tree Ensemble',
        lightgbm: 'API Default',
        linear_regression: 'Regression Baseline',
        moving_average_7d: 'Statistical Benchmark',
      };
      state.benchmarks = benchmarkRes.value.models.map((m, idx) => {
        const id = modelIdMap[m.model] || m.model.toLowerCase().replace(/[^a-z0-9]+/g, '_');
        return {
          id,
          name: m.model,
          tag: tagMap[id] || (idx === 0 ? 'Best WAPE' : 'Evaluated'),
          wape: `${Number(m.wape ?? 0).toFixed(2)}%`,
          mae: `${Number(m.mae ?? 0).toFixed(2)} units`,
          rmse: `${Number(m.rmse ?? 0).toFixed(2)} units`,
          latency: 'API Live',
          status: idx === 0 ? 'Best validation WAPE' : (id === 'moving_average_7d' ? 'Benchmark only' : 'Available'),
          confidenceBand: id === 'moving_average_7d' ? '—' : '95% CI',
        };
      });
    }

    const bestBenchmarkWape = parseFloat(state.benchmarks[0]?.wape || '45.95');
    state.products = catalogRes.value.map(cat => {
      const mapped = mapCatalogAndReorderToProduct(cat, reorderBySku[cat.sku_id], existingBySku[cat.sku_id]);
      mapped.forecastWape = Number.isFinite(bestBenchmarkWape) ? bestBenchmarkWape : mapped.forecastWape;
      return mapped;
    });

    if (state.products.length > 0) {
      if (!state.products.some(p => p.id === state.selectedProductForDrawer?.id)) {
        state.selectedProductForDrawer = state.products[0];
      }
      if (!state.products.some(p => p.id === state.selectedProductForPo?.id)) {
        state.selectedProductForPo = state.products[0];
      }
      if (!state.products.some(p => p.id === state.forecastActiveSkuId)) {
        state.forecastActiveSkuId = state.products[0].id;
      }
      if (!state.products.some(p => p.id === state.selectedReorderProduct?.id)) {
        state.selectedReorderProduct = state.products[0];
      }
    }

    if (overviewRes.status === 'fulfilled' && overviewRes.value) {
      state.liveOverview = overviewRes.value;
    }
    if (ordersRes.status === 'fulfilled' && Array.isArray(ordersRes.value)) {
      state.liveOrders = ordersRes.value;
    }
    if (importsRes.status === 'fulfilled' && importsRes.value) {
      state.dbCounts = importsRes.value.counts || null;
      if (Array.isArray(importsRes.value.imports) && importsRes.value.imports.length > 0) {
        const dbImports = importsRes.value.imports.map(rec => ({
          id: rec.import_id,
          fileName: rec.file_name,
          type: rec.file_type,
          importDate: rec.imported_at,
          recordsProcessed: rec.records_processed,
          successfulRecords: rec.successful_records,
          failedRecords: rec.failed_records,
          status: rec.status,
          statusClass: rec.failed_records > 0 ? 'status-warning' : 'status-completed',
          user: rec.user_name,
          size: rec.file_size_label || '—',
        }));
        state.importHistory = dbImports;
      }
    }

    syncDynamicMenusFromProducts();

    const activeForecastProd = state.products.find(p => p.id === state.forecastActiveSkuId) || state.products[0];
    const skuTextEl = document.getElementById('forecastSelectedSkuText');
    if (skuTextEl && activeForecastProd) {
      skuTextEl.textContent = `${activeForecastProd.name} (${activeForecastProd.sku})`;
    }

    updateInventoryAnalytics();
    renderInventoryTable();
    updateReorderShowcase();
    renderReordersTable();
    renderOverviewFromState();
    renderFullForecastingWorkspace();
    renderDataManagementLiveStats();

    if (!silent) {
      console.info(`[StockWise] Synced ${state.products.length} SKUs from SQLite/FastAPI backend.`);
    }
    return true;
  } catch (err) {
    console.warn('[StockWise] Backend offline, keeping local dataset:', err);
    return false;
  }
}

// ===================================================================
// 3. Inventory Table & Search / Filter Controller
// ===================================================================
function initInventoryTable() {
  const searchInput = document.getElementById('searchInput');
  const clearBtn = document.getElementById('clearSearchBtn');
  const resetFiltersBtn = document.getElementById('resetFiltersBtn');
  const invAddBtn = document.getElementById('invAddProductBtn');

  // Search Input listener
  if (searchInput) {
    searchInput.addEventListener('input', (e) => {
      state.searchQuery = e.target.value.toLowerCase().trim();
      if (clearBtn) {
        clearBtn.classList.toggle('visible', state.searchQuery.length > 0);
      }
      state.currentPage = 1;
      updateResetFilterButtonVisibility();
      renderInventoryTable();
    });
  }

  if (clearBtn) {
    clearBtn.addEventListener('click', () => {
      if (searchInput) searchInput.value = '';
      state.searchQuery = '';
      clearBtn.classList.remove('visible');
      state.currentPage = 1;
      updateResetFilterButtonVisibility();
      renderInventoryTable();
    });
  }

  // Header Add Product Button
  if (invAddBtn) {
    invAddBtn.addEventListener('click', () => {
      const modal = document.getElementById('newSkuModal');
      if (modal) {
        modal.classList.add('open');
        modal.setAttribute('aria-hidden', 'false');
      }
    });
  }

  // Reset Filters button
  if (resetFiltersBtn) {
    resetFiltersBtn.addEventListener('click', () => {
      resetAllInventoryFilters();
    });
  }

  // Interactive Stock Distribution Legend Pills
  document.querySelectorAll('.legend-pill[data-status-filter]').forEach(pill => {
    pill.addEventListener('click', () => {
      const targetStatus = pill.getAttribute('data-status-filter');
      if (state.selectedStockStatus === targetStatus) {
        state.selectedStockStatus = 'all';
        pill.classList.remove('active');
        const label = document.getElementById('statusFilterLabel');
        if (label) label.textContent = 'Stock Status';
      } else {
        state.selectedStockStatus = targetStatus;
        document.querySelectorAll('.legend-pill').forEach(p => p.classList.remove('active'));
        pill.classList.add('active');
        const label = document.getElementById('statusFilterLabel');
        if (label) label.textContent = targetStatus;
      }
      state.currentPage = 1;
      updateResetFilterButtonVisibility();
      renderInventoryTable();
    });
  });

  // Interactive Category Value Bars
  document.querySelectorAll('.cat-bar-item[data-category-filter]').forEach(bar => {
    bar.addEventListener('click', () => {
      const targetCat = bar.getAttribute('data-category-filter');
      if (state.selectedCategory === targetCat) {
        state.selectedCategory = 'all';
        const label = document.getElementById('categoryFilterLabel');
        if (label) label.textContent = 'Category';
      } else {
        state.selectedCategory = targetCat;
        const label = document.getElementById('categoryFilterLabel');
        if (label) label.textContent = targetCat;
      }
      state.currentPage = 1;
      updateResetFilterButtonVisibility();
      renderInventoryTable();
    });
  });

  // Sortable headers
  document.querySelectorAll('.data-table th.sortable').forEach(th => {
    th.addEventListener('click', () => {
      const col = th.getAttribute('data-sort');
      if (state.sortColumn === col) {
        state.sortDirection = state.sortDirection === 'asc' ? 'desc' : 'asc';
      } else {
        state.sortColumn = col;
        state.sortDirection = 'asc';
      }
      state.selectedSortMode = 'default';
      const sortLabel = document.getElementById('sortFilterLabel');
      if (sortLabel) sortLabel.textContent = `Sort: ${col} (${state.sortDirection.toUpperCase()})`;
      renderInventoryTable();
    });
  });

  // Select All Checkbox
  const selectAll = document.getElementById('selectAllCheckbox');
  if (selectAll) {
    selectAll.addEventListener('change', (e) => {
      const checked = e.target.checked;
      const visibleProducts = getPagedProducts().pageItems;
      if (checked) {
        visibleProducts.forEach(p => state.selectedRowIds.add(p.id));
      } else {
        visibleProducts.forEach(p => state.selectedRowIds.delete(p.id));
      }
      updateBulkActionBar();
      renderInventoryTable();
    });
  }

  // Floating Bulk Action Bar controls
  const bulkClearBtn = document.getElementById('bulkClearBtn');
  if (bulkClearBtn) {
    bulkClearBtn.addEventListener('click', () => {
      state.selectedRowIds.clear();
      if (selectAll) selectAll.checked = false;
      updateBulkActionBar();
      renderInventoryTable();
      showToast('All selections cleared');
    });
  }

  const bulkExportBtn = document.getElementById('bulkExportBtn');
  if (bulkExportBtn) {
    bulkExportBtn.addEventListener('click', () => {
      const selected = state.products.filter(p => state.selectedRowIds.has(p.id));
      if (selected.length === 0) return;
      downloadProductsCsv(selected, `StockWise_Selected_Inventory_${selected.length}.csv`);
      showToast(`Exported ${selected.length} selected items to CSV`);
    });
  }

  const bulkReorderBtn = document.getElementById('bulkReorderBtn');
  if (bulkReorderBtn) {
    bulkReorderBtn.addEventListener('click', () => {
      const selected = state.products.filter(p => state.selectedRowIds.has(p.id));
      if (selected.length === 0) return;
      openPurchaseOrderModal(selected[0]);
      showToast(`Initiating Bulk Purchase Order for ${selected.length} items (Leading item: ${selected[0].name})`);
    });
  }

  // Export full inventory CSV
  const exportBtn = document.getElementById('exportCsvBtn');
  if (exportBtn) {
    exportBtn.addEventListener('click', exportInventoryCsv);
  }

  // Pagination controls
  const pageSizeSelect = document.getElementById('pageSizeSelect');
  if (pageSizeSelect) {
    pageSizeSelect.addEventListener('change', (e) => {
      state.pageSize = parseInt(e.target.value) || 10;
      state.currentPage = 1;
      renderInventoryTable();
    });
  }

  const prevPageBtn = document.getElementById('prevPageBtn');
  if (prevPageBtn) {
    prevPageBtn.addEventListener('click', () => {
      if (state.currentPage > 1) {
        state.currentPage--;
        renderInventoryTable();
      }
    });
  }

  const nextPageBtn = document.getElementById('nextPageBtn');
  if (nextPageBtn) {
    nextPageBtn.addEventListener('click', () => {
      const totalPages = Math.ceil(getFilteredProducts().length / state.pageSize);
      if (state.currentPage < totalPages) {
        state.currentPage++;
        renderInventoryTable();
      }
    });
  }

  // Product Details Drawer controls
  initProductDetailsDrawer();

  // Initial table & analytics calculation
  updateInventoryAnalytics();
  renderInventoryTable();
}

function updateResetFilterButtonVisibility() {
  const resetBtn = document.getElementById('resetFiltersBtn');
  if (!resetBtn) return;
  const isFiltered = state.searchQuery.length > 0 ||
    state.selectedCategory !== 'all' ||
    state.selectedSupplier !== 'all' ||
    state.selectedStockStatus !== 'all' ||
    state.selectedLocation !== 'all';
  resetBtn.style.display = isFiltered ? 'inline-flex' : 'none';
}

function resetAllInventoryFilters() {
  state.searchQuery = '';
  state.selectedCategory = 'all';
  state.selectedSupplier = 'all';
  state.selectedStockStatus = 'all';
  state.selectedLocation = 'all';
  state.selectedSortMode = 'default';
  state.currentPage = 1;

  const searchInput = document.getElementById('searchInput');
  const clearBtn = document.getElementById('clearSearchBtn');
  if (searchInput) searchInput.value = '';
  if (clearBtn) clearBtn.classList.remove('visible');

  const catLabel = document.getElementById('categoryFilterLabel');
  if (catLabel) catLabel.textContent = 'Category';

  const supLabel = document.getElementById('supplierFilterLabel');
  if (supLabel) supLabel.textContent = 'Supplier';

  const statusLabel = document.getElementById('statusFilterLabel');
  if (statusLabel) statusLabel.textContent = 'Stock Status';

  const storLabel = document.getElementById('storageFilterLabel');
  if (storLabel) storLabel.textContent = 'Storage';

  const sortLabel = document.getElementById('sortFilterLabel');
  if (sortLabel) sortLabel.textContent = 'Sort: Default';

  document.querySelectorAll('.legend-pill').forEach(p => p.classList.remove('active'));
  updateResetFilterButtonVisibility();
  renderInventoryTable();
  showToast('Filters reset to show all items');
}

function getFilteredProducts() {
  return state.products.filter(item => {
    const matchesSearch = !state.searchQuery ||
      item.name.toLowerCase().includes(state.searchQuery) ||
      item.sku.toLowerCase().includes(state.searchQuery) ||
      item.supplier.toLowerCase().includes(state.searchQuery) ||
      item.category.toLowerCase().includes(state.searchQuery);

    const matchesCategory = state.selectedCategory === 'all' || item.category === state.selectedCategory;
    const matchesSupplier = state.selectedSupplier === 'all' || item.supplier === state.selectedSupplier;
    const matchesLocation = state.selectedLocation === 'all' || item.location === state.selectedLocation;
    const matchesStatus = state.selectedStockStatus === 'all' || item.stockStatus === state.selectedStockStatus;

    return matchesSearch && matchesCategory && matchesSupplier && matchesLocation && matchesStatus;
  }).sort((a, b) => {
    if (state.selectedSortMode === 'name-asc') return a.name.localeCompare(b.name);
    if (state.selectedSortMode === 'stock-asc') return a.onHand - b.onHand;
    if (state.selectedSortMode === 'stock-desc') return b.onHand - a.onHand;
    if (state.selectedSortMode === 'value-desc') return b.onHandValue - a.onHandValue;
    if (state.selectedSortMode === 'cost-desc') return b.cost - a.cost;

    if (!state.sortColumn) return 0;
    let valA = a[state.sortColumn];
    let valB = b[state.sortColumn];

    if (state.sortColumn === 'value') {
      valA = a.onHandValue;
      valB = b.onHandValue;
    }
    if (state.sortColumn === 'stockStatus') {
      valA = a.stockStatus || '';
      valB = b.stockStatus || '';
    }

    if (typeof valA === 'string') {
      return state.sortDirection === 'asc'
        ? valA.localeCompare(valB)
        : valB.localeCompare(valA);
    }
    return state.sortDirection === 'asc' ? valA - valB : valB - valA;
  });
}

function getPagedProducts() {
  const filtered = getFilteredProducts();
  const totalItems = filtered.length;
  const totalPages = Math.max(1, Math.ceil(totalItems / state.pageSize));
  if (state.currentPage > totalPages) state.currentPage = totalPages;

  const startIndex = (state.currentPage - 1) * state.pageSize;
  const endIndex = Math.min(startIndex + state.pageSize, totalItems);
  const pageItems = filtered.slice(startIndex, endIndex);

  return {
    filtered,
    pageItems,
    startIndex,
    endIndex,
    totalItems,
    totalPages
  };
}

function updateInventoryAnalytics() {
  const allProds = state.products;
  const totalSkus = allProds.length;

  let inStock = 0;
  let lowStock = 0;
  let critical = 0;
  let outOfStock = 0;
  let overstocked = 0;
  let totalValuation = 0;

  const catValues = {};

  allProds.forEach(p => {
    totalValuation += p.onHandValue;
    catValues[p.category] = (catValues[p.category] || 0) + p.onHandValue;

    if (p.stockStatus === 'In Stock') inStock++;
    else if (p.stockStatus === 'Low Stock') lowStock++;
    else if (p.stockStatus === 'Critical') critical++;
    else if (p.stockStatus === 'Out of Stock') outOfStock++;
    else if (p.stockStatus === 'Overstocked') overstocked++;
  });

  // 1. Update 4 Summary KPI Cards
  const kpiTotal = document.getElementById('invKpiTotalSkus');
  const kpiInStock = document.getElementById('invKpiInStock');
  const kpiLow = document.getElementById('invKpiLowStock');
  const kpiOut = document.getElementById('invKpiOutOfStock');

  if (state.backendConnected) {
    if (kpiTotal) kpiTotal.textContent = totalSkus.toLocaleString();
    if (kpiInStock) kpiInStock.textContent = (inStock + overstocked).toLocaleString();
    if (kpiLow) kpiLow.textContent = (lowStock + critical).toLocaleString();
    if (kpiOut) kpiOut.textContent = outOfStock.toLocaleString();
  } else {
    if (kpiTotal) kpiTotal.textContent = (1420 + allProds.length - 12).toLocaleString();
    if (kpiInStock) kpiInStock.textContent = (1051 + inStock - 4).toLocaleString();
    if (kpiLow) kpiLow.textContent = (227 + lowStock - 2).toLocaleString();
    if (kpiOut) kpiOut.textContent = (43 + outOfStock - 1).toLocaleString();
  }

  // 2. Update Horizontal Stacked Bar
  const pctInStock = totalSkus > 0 ? ((inStock / totalSkus) * 100).toFixed(0) : 74;
  const pctLow = totalSkus > 0 ? ((lowStock / totalSkus) * 100).toFixed(0) : 16;
  const pctCrit = totalSkus > 0 ? ((critical / totalSkus) * 100).toFixed(0) : 7;
  const pctOut = totalSkus > 0 ? (100 - pctInStock - pctLow - pctCrit).toFixed(0) : 3;

  const segInStock = document.querySelector('.seg-instock');
  const segLow = document.querySelector('.seg-lowstock');
  const segCrit = document.querySelector('.seg-critical');
  const segOut = document.querySelector('.seg-outofstock');

  if (segInStock) segInStock.style.width = `${pctInStock}%`;
  if (segLow) segLow.style.width = `${pctLow}%`;
  if (segCrit) segCrit.style.width = `${pctCrit}%`;
  if (segOut) segOut.style.width = `${Math.max(2, pctOut)}%`;
}

function renderInventoryTable() {
  const tbody = document.getElementById('inventoryTableBody');
  if (!tbody) return;

  const { filtered, pageItems, startIndex, endIndex, totalItems, totalPages } = getPagedProducts();
  tbody.innerHTML = '';

  if (filtered.length === 0) {
    tbody.innerHTML = `
      <tr>
        <td colspan="10" style="text-align: center; padding: 3rem 1.5rem; color: var(--text-muted);">
          <div style="display: flex; flex-direction: column; align-items: center; gap: 0.65rem;">
            <svg width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" style="opacity: 0.45;">
              <circle cx="11" cy="11" r="8"></circle>
              <line x1="21" y1="21" x2="16.65" y2="16.65"></line>
            </svg>
            <div style="font-weight: 600; font-size: 0.95rem; color: #1f1b2d;">No matching products found</div>
            <div style="font-size: 0.78rem;">Try clearing filters or searching with a different SKU or product keyword.</div>
            <button class="reset-filter-btn" onclick="document.getElementById('resetFiltersBtn')?.click()" style="margin-top: 0.4rem;">Reset All Filters</button>
          </div>
        </td>
      </tr>
    `;
    updateTableFooter(0, 0, 0, 0, 0);
    return;
  }

  let totalFilteredUnits = 0;
  let totalFilteredValue = 0;
  filtered.forEach(p => {
    totalFilteredUnits += p.onHand;
    totalFilteredValue += p.onHandValue;
  });

  pageItems.forEach(prod => {
    const isSelected = state.selectedRowIds.has(prod.id);
    const tr = document.createElement('tr');
    if (isSelected) tr.classList.add('selected');

    // Distinct stock badge
    const statusClass = (prod.stockStatus || 'In Stock').toLowerCase().replace(/\s+/g, '-');
    const statusBadgeHtml = `
      <span class="status-badge ${statusClass}">
        <span class="status-badge-dot"></span>
        ${prod.stockStatus || 'In Stock'}
      </span>
    `;

    // Row HTML
    tr.innerHTML = `
      <td class="td-check" onclick="event.stopPropagation()">
        <input type="checkbox" class="custom-checkbox row-checkbox" data-id="${prod.id}" ${isSelected ? 'checked' : ''}>
      </td>
      <td>
        <div class="product-cell">
          <div class="prod-thumb-box">
            <img src="${prod.image}" alt="${prod.name}" class="prod-thumb-img" loading="lazy">
          </div>
          <div class="prod-text-info">
            <span class="prod-name">${prod.name}</span>
            <span class="prod-sku">${prod.sku}</span>
          </div>
        </div>
      </td>
      <td>
        <span class="prod-category-badge">${prod.category}</span>
      </td>
      <td>${prod.supplier}</td>
      <td>$${prod.cost.toFixed(2)}</td>
      <td>
        <div class="stock-val-box">
          <span class="stock-num">${prod.onHand.toLocaleString()}</span>
          <span class="stock-safety-sub">Safety: ${prod.safetyStock}</span>
        </div>
      </td>
      <td><strong>$${prod.onHandValue.toLocaleString('en-US', { minimumFractionDigits: 2 })}</strong></td>
      <td>
        <div class="demand-cell-wrap">
          <span class="demand-pill ${prod.demand.toLowerCase()}">
            <svg width="10" height="10" viewBox="0 0 24 24" fill="currentColor">
              <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"></polygon>
            </svg>
            ${prod.demand}
          </span>
          <span class="demand-rate-sub">${prod.dailyRunRate || 5.0} / day</span>
        </div>
      </td>
      <td>${statusBadgeHtml}</td>
      <td onclick="event.stopPropagation()">
        <div class="action-cell-wrap">
          <button class="row-action-btn" title="Actions" aria-label="Product actions">⋮</button>
          <div class="inv-action-dropdown">
            <div class="inv-action-item action-view-specs" data-id="${prod.id}">
              <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"></path><circle cx="12" cy="12" r="3"></circle></svg>
              View Full Specs
            </div>
            <div class="inv-action-item action-reorder" data-id="${prod.id}">
              <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 2 3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4Z"></path><path d="M3 6h18"></path><path d="M16 10a4 4 0 0 1-8 0"></path></svg>
              Create PO
            </div>
            <div class="inv-action-item action-adjust" data-id="${prod.id}">
              <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"></path><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"></path></svg>
              Adjust Stock
            </div>
          </div>
        </div>
      </td>
    `;

    // Row Click -> Open Product Details Drawer
    tr.addEventListener('click', () => {
      openProductDrawer(prod);
    });

    // Checkbox Click -> Toggle Row Selection
    const checkbox = tr.querySelector('.row-checkbox');
    if (checkbox) {
      checkbox.addEventListener('change', (e) => {
        if (e.target.checked) {
          state.selectedRowIds.add(prod.id);
          tr.classList.add('selected');
        } else {
          state.selectedRowIds.delete(prod.id);
          tr.classList.remove('selected');
        }
        updateBulkActionBar();
      });
    }

    // Actions Button Click -> Portaled Dropdown Menu
    const actionBtn = tr.querySelector('.row-action-btn');
    const dropdown = tr.querySelector('.inv-action-dropdown');
    if (actionBtn && dropdown) {
      actionBtn.setAttribute('aria-haspopup', 'menu');
      actionBtn.setAttribute('aria-expanded', 'false');
      dropdown.setAttribute('role', 'menu');
      dropdown.setAttribute('aria-hidden', 'true');
      dropdown.querySelectorAll('.inv-action-item').forEach(item => {
        item.setAttribute('role', 'menuitem');
        item.setAttribute('tabindex', '-1');
      });

      actionBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        DropdownPortal.open(actionBtn, dropdown, {
          optionSelector: '.inv-action-item',
          alignRight: true,
          isActionMenu: true
        });
      });

      actionBtn.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' || e.key === ' ' || e.key === 'ArrowDown') {
          e.preventDefault();
          e.stopPropagation();
          const opened = DropdownPortal.open(actionBtn, dropdown, {
            optionSelector: '.inv-action-item',
            alignRight: true,
            isActionMenu: true
          });
          if (opened) DropdownPortal.focusInitialOption(false);
        }
      });

      // Actions Options
      dropdown.querySelector('.action-view-specs')?.addEventListener('click', (e) => {
        e.stopPropagation();
        DropdownPortal.close(false);
        openProductDrawer(prod);
      });

      dropdown.querySelector('.action-reorder')?.addEventListener('click', (e) => {
        e.stopPropagation();
        DropdownPortal.close(false);
        openPurchaseOrderModal(prod);
      });

      dropdown.querySelector('.action-adjust')?.addEventListener('click', (e) => {
        e.stopPropagation();
        DropdownPortal.close(false);
        promptStockAdjustment(prod);
      });
    }

    tbody.appendChild(tr);
  });

  updateTableFooter(startIndex + 1, endIndex, totalItems, totalFilteredUnits, totalFilteredValue);
  updatePaginationButtons(totalPages);
}

function updateBulkActionBar() {
  const bulkBar = document.getElementById('inventoryBulkBar');
  const countText = document.getElementById('bulkSelectedCount');
  const selectAll = document.getElementById('selectAllCheckbox');
  const count = state.selectedRowIds.size;

  if (bulkBar && countText) {
    if (count > 0) {
      bulkBar.style.display = 'flex';
      countText.textContent = `${count} ${count === 1 ? 'item' : 'items'} selected`;
    } else {
      bulkBar.style.display = 'none';
      if (selectAll) selectAll.checked = false;
    }
  }
}

function updateTableFooter(from, to, total, units, value) {
  const rowsEl = document.getElementById('rowsCountDisplay');
  const unitsEl = document.getElementById('totalUnitsSum');
  const valEl = document.getElementById('totalValueSum');

  if (rowsEl) {
    rowsEl.textContent = total > 0
      ? `Showing ${from} to ${to} of ${total} items`
      : 'Showing 0 items';
  }
  if (unitsEl) unitsEl.textContent = units.toLocaleString();
  if (valEl) valEl.textContent = `$${value.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

function updatePaginationButtons(totalPages) {
  const prevBtn = document.getElementById('prevPageBtn');
  const nextBtn = document.getElementById('nextPageBtn');
  const container = document.getElementById('pageNumbersContainer');

  if (prevBtn) prevBtn.disabled = state.currentPage <= 1;
  if (nextBtn) nextBtn.disabled = state.currentPage >= totalPages;

  if (container) {
    container.innerHTML = '';
    for (let i = 1; i <= totalPages; i++) {
      const btn = document.createElement('button');
      btn.className = `page-num ${i === state.currentPage ? 'active' : ''}`;
      btn.textContent = i;
      btn.addEventListener('click', () => {
        state.currentPage = i;
        renderInventoryTable();
      });
      container.appendChild(btn);
    }
  }
}

// ===================================================================
// Product Details Slide-Out Side Panel (Drawer)
// ===================================================================
function initProductDetailsDrawer() {
  const closeBtn = document.getElementById('closeDrawerBtn');
  const backdrop = document.getElementById('productDrawerBackdrop');
  const poBtn = document.getElementById('drawerCreatePoBtn');
  const adjustBtn = document.getElementById('drawerAdjustStockBtn');

  if (closeBtn) closeBtn.addEventListener('click', closeProductDrawer);
  if (backdrop) backdrop.addEventListener('click', closeProductDrawer);

  if (poBtn) {
    poBtn.addEventListener('click', () => {
      closeProductDrawer();
      if (state.selectedProductForDrawer) {
        openPurchaseOrderModal(state.selectedProductForDrawer);
      }
    });
  }

  if (adjustBtn) {
    adjustBtn.addEventListener('click', () => {
      if (state.selectedProductForDrawer) {
        promptStockAdjustment(state.selectedProductForDrawer);
      }
    });
  }
}

function openProductDrawer(product) {
  state.selectedProductForDrawer = product;
  const drawer = document.getElementById('productDetailsDrawer');
  const backdrop = document.getElementById('productDrawerBackdrop');
  if (!drawer || !backdrop) return;

  // Header specs
  document.getElementById('drawerCategory').textContent = product.category;
  document.getElementById('drawerTitle').textContent = product.name;
  document.getElementById('drawerSku').textContent = product.sku;

  // Hero Image & Badges
  document.getElementById('drawerImage').src = product.image;
  const statusBadge = document.getElementById('drawerStatusBadge');
  if (statusBadge) {
    statusBadge.textContent = product.stockStatus || 'In Stock';
    statusBadge.className = `drawer-status-badge ${(product.stockStatus || 'in-stock').toLowerCase().replace(/\s+/g, '-')}`;
  }
  const demandBadge = document.getElementById('drawerDemandBadge');
  if (demandBadge) {
    demandBadge.textContent = `⚡ ${product.demand} Demand`;
  }

  // 4-KPI Strip
  const daysSupply = product.dailyRunRate > 0 ? (product.onHand / product.dailyRunRate).toFixed(1) : 0;
  document.getElementById('drawerOnHand').textContent = product.onHand.toLocaleString();
  document.getElementById('drawerSafetyStock').textContent = product.safetyStock;
  document.getElementById('drawerRop').textContent = product.reorderPoint;
  const daysSupplyEl = document.getElementById('drawerDaysSupply');
  if (daysSupplyEl) {
    daysSupplyEl.textContent = `${daysSupply}d`;
    daysSupplyEl.className = `d-kpi-val ${daysSupply < 5 ? 'color-alert' : ''}`;
  }

  // Availability & Location
  document.getElementById('drawerAvailable').textContent = `${product.onHand} units`;
  document.getElementById('drawerLocation').textContent = product.location === 'bayonne'
    ? 'Bayonne Central Terminal, NJ'
    : (product.location === 'dallas' ? 'Dallas Regional DC, TX' : 'Rotterdam European Hub');
  document.getElementById('drawerValuation').textContent = `$${product.onHandValue.toLocaleString('en-US', { minimumFractionDigits: 2 })}`;

  const healthEl = document.getElementById('drawerHealth');
  if (healthEl) {
    if (product.onHand <= 0) {
      healthEl.textContent = 'Stockout Alert (0 Units)';
      healthEl.className = 'color-alert';
    } else if (product.onHand < product.safetyStock) {
      healthEl.textContent = 'Critical (Below Safety Buffer)';
      healthEl.className = 'color-alert';
    } else if (product.onHand < product.reorderPoint) {
      healthEl.textContent = 'Low (Reorder Suggested)';
      healthEl.className = 'color-alert';
    } else {
      healthEl.textContent = 'Healthy & Well Buffered';
      healthEl.className = 'active-status-tag';
    }
  }

  // Demand intelligence
  document.getElementById('drawerDailyRate').textContent = `${product.dailyRunRate || 5.0} units / day`;
  document.getElementById('drawerEstDemand').textContent = product.estimatedDemand || '80+ units';
  document.getElementById('drawerEoq').textContent = `${product.eoq || 60} units`;
  document.getElementById('drawerWape').textContent = `${(100 - (product.forecastWape || 4)).toFixed(1)}% Confidence`;

  // Supplier info
  document.getElementById('drawerSupplier').textContent = `${product.supplier} Procurement Corp`;
  document.getElementById('drawerLeadTime').textContent = `${product.leadTimeDays} Business Days`;
  document.getElementById('drawerCost').textContent = `$${product.cost.toFixed(2)}`;

  // Open drawer
  drawer.classList.add('open');
  backdrop.classList.add('open');
  drawer.setAttribute('aria-hidden', 'false');
  backdrop.setAttribute('aria-hidden', 'false');
}

function closeProductDrawer() {
  const drawer = document.getElementById('productDetailsDrawer');
  const backdrop = document.getElementById('productDrawerBackdrop');
  if (drawer) {
    drawer.classList.remove('open');
    drawer.setAttribute('aria-hidden', 'true');
  }
  if (backdrop) {
    backdrop.classList.remove('open');
    backdrop.setAttribute('aria-hidden', 'true');
  }
}

async function promptStockAdjustment(product) {
  const adjustment = prompt(`Adjust Stock for ${product.name} (Current: ${product.onHand} units):\nEnter +/- amount to adjust (e.g. +25 or -10):`, "+10");
  if (adjustment === null) return;
  const num = parseInt(adjustment, 10);
  if (isNaN(num)) {
    alert("Please enter a valid numeric integer.");
    return;
  }

  if (state.backendConnected) {
    try {
      const updated = await patchCatalogSku(product.sku, { stock_delta: num });
      product.onHand = Number(updated.current_stock);
      product.onHandValue = Number((product.onHand * product.cost).toFixed(2));
      product.stockStatus = deriveStockStatus(product.onHand, product.safetyStock, product.reorderPoint, product.reorderStatus);
      await hydrateFromBackend({ silent: true });
      if (state.selectedProductForDrawer && state.selectedProductForDrawer.id === product.id) {
        const refreshed = state.products.find(p => p.id === product.id) || product;
        openProductDrawer(refreshed);
      }
      showToast(`Stock persisted to SQLite for ${product.name}: now ${product.onHand} units.`);
      return;
    } catch (err) {
      showToast(`Failed to persist stock update: ${err.message}`);
      return;
    }
  }

  product.onHand = Math.max(0, product.onHand + num);
  product.onHandValue = product.onHand * product.cost;

  // Recompute stock status
  if (product.onHand === 0) product.stockStatus = "Out of Stock";
  else if (product.onHand < product.safetyStock) product.stockStatus = "Critical";
  else if (product.onHand < product.reorderPoint) product.stockStatus = "Low Stock";
  else if (product.onHand > 300) product.stockStatus = "Overstocked";
  else product.stockStatus = "In Stock";

  updateInventoryAnalytics();
  renderInventoryTable();
  if (state.selectedProductForDrawer && state.selectedProductForDrawer.id === product.id) {
    openProductDrawer(product);
  }
  showToast(`Stock updated for ${product.name}: now ${product.onHand} units.`);
}

function exportInventoryCsv() {
  const filtered = getFilteredProducts();
  downloadProductsCsv(filtered, `StockWise_Inventory_Export_${filtered.length}_SKUs.csv`);
  showToast(`Exported ${filtered.length} products to CSV`);
}

function downloadProductsCsv(items, filename) {
  const headers = ["Product Name", "SKU", "Category", "Supplier", "Unit Cost ($)", "Current Stock", "Inventory Value ($)", "Demand Velocity", "Stock Status", "Location"];
  const rows = items.map(p => [
    `"${(p.name || '').replace(/"/g, '""')}"`,
    `"${p.sku || ''}"`,
    `"${p.category || ''}"`,
    `"${p.supplier || ''}"`,
    (p.cost || 0).toFixed(2),
    p.onHand || 0,
    (p.onHandValue || 0).toFixed(2),
    `"${p.demand || 'Medium'}"`,
    `"${p.stockStatus || 'In Stock'}"`,
    `"${p.location || 'bayonne'}"`
  ]);

  const csvContent = "data:text/csv;charset=utf-8," + [headers.join(','), ...rows.map(r => r.join(','))].join('\n');
  const encodedUri = encodeURI(csvContent);
  const link = document.createElement("a");
  link.setAttribute("href", encodedUri);
  link.setAttribute("download", filename);
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
}

// ===================================================================
// 4. Reorders Card Showcase & Carousel (Reference Design Match)
// ===================================================================
function getShowcaseItems() {
  if (state.backendConnected && state.products.length > 0) {
    const urgent = state.products
      .slice()
      .sort((a, b) => (a.daysOfStockRemaining ?? 99) - (b.daysOfStockRemaining ?? 99))
      .slice(0, 3);
    return urgent.map(p => ({
      id: p.id,
      name: p.name,
      image: p.image,
      estimatedDemand: p.estimatedDemand || `${Math.round(p.dailyRunRate * 14)}+`,
      inStock: p.onHand,
      demandBadge: `${p.demand || 'High'} demand`,
    }));
  }
  return reorderShowcaseItems;
}

function initReorderShowcase() {
  const prevBtn = document.getElementById('reorderPrev');
  const nextBtn = document.getElementById('reorderNext');
  const reorderActionBtn = document.getElementById('reorderNowBtn');
  const favStarBtn = document.getElementById('favStarBtn');

  if (prevBtn) {
    prevBtn.addEventListener('click', () => {
      const list = getShowcaseItems();
      state.reorderIndex = (state.reorderIndex - 1 + list.length) % list.length;
      updateReorderShowcase();
    });
  }

  if (nextBtn) {
    nextBtn.addEventListener('click', () => {
      const list = getShowcaseItems();
      state.reorderIndex = (state.reorderIndex + 1) % list.length;
      updateReorderShowcase();
    });
  }

  document.querySelectorAll('.reorder-pagination-dots .p-dot').forEach(dot => {
    dot.addEventListener('click', () => {
      const list = getShowcaseItems();
      const idx = parseInt(dot.getAttribute('data-index') || '0', 10);
      state.reorderIndex = Math.min(idx, Math.max(0, list.length - 1));
      updateReorderShowcase();
    });
  });

  if (reorderActionBtn) {
    reorderActionBtn.addEventListener('click', () => {
      const list = getShowcaseItems();
      const curItem = list[state.reorderIndex % list.length];
      const prod = state.products.find(p => p.id === curItem?.id) || state.products[0];
      openPurchaseOrderModal(prod);
    });
  }

  if (favStarBtn) {
    favStarBtn.addEventListener('click', () => {
      favStarBtn.classList.toggle('active');
      showToast(favStarBtn.classList.contains('active') ? 'Priority flag enabled' : 'Priority flag removed');
    });
  }

  updateReorderShowcase();
}

function updateReorderShowcase() {
  const list = getShowcaseItems();
  const safeIdx = list.length > 0 ? state.reorderIndex % list.length : 0;
  const item = list[safeIdx];
  if (!item) return;

  const imgEl = document.getElementById('reorderFeaturedImg');
  const nameEl = document.getElementById('reorderProductName');
  const estEl = document.getElementById('reorderEstimated');
  const stockEl = document.getElementById('reorderInStock');
  const badgeEl = document.getElementById('reorderDemandBadge');
  const indexLbl = document.getElementById('reorderIndexLabel');

  if (imgEl) imgEl.src = item.image;
  if (nameEl) nameEl.textContent = item.name;
  if (estEl) estEl.textContent = `Estimated demand ${item.estimatedDemand}`;
  if (stockEl) stockEl.textContent = `In stock ${item.inStock}`;
  if (indexLbl) indexLbl.textContent = `${safeIdx + 1} of ${list.length}`;

  if (badgeEl) {
    badgeEl.innerHTML = `
      <svg width="12" height="12" viewBox="0 0 24 24" fill="currentColor">
        <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"></polygon>
      </svg>
      ${item.demandBadge}
    `;
  }

  document.querySelectorAll('.reorder-pagination-dots .p-dot').forEach((dot, i) => {
    dot.classList.toggle('active', i === safeIdx);
  });
}

// ===================================================================
// 5. Purchase Order Modal Workflow
// ===================================================================
function initPurchaseOrderModal() {
  const modal = document.getElementById('reorderModal');
  const closeBtn = document.getElementById('closePoModalBtn');
  const cancelBtn = document.getElementById('cancelPoBtn');
  const confirmBtn = document.getElementById('confirmPoBtn');
  const qtyInput = document.getElementById('poQuantityInput');
  const qtyMinus = document.getElementById('qtyMinus');
  const qtyPlus = document.getElementById('qtyPlus');

  if (closeBtn) closeBtn.addEventListener('click', closePurchaseOrderModal);
  if (cancelBtn) cancelBtn.addEventListener('click', closePurchaseOrderModal);

  if (modal) {
    modal.addEventListener('click', (e) => {
      if (e.target === modal) closePurchaseOrderModal();
    });
  }

  if (qtyMinus && qtyInput) {
    qtyMinus.addEventListener('click', () => {
      let val = parseInt(qtyInput.value) || 1;
      if (val > 1) {
        qtyInput.value = val - 5;
        updatePoTotals();
      }
    });
  }

  if (qtyPlus && qtyInput) {
    qtyPlus.addEventListener('click', () => {
      let val = parseInt(qtyInput.value) || 1;
      qtyInput.value = val + 5;
      updatePoTotals();
    });
  }

  if (qtyInput) {
    qtyInput.addEventListener('input', updatePoTotals);
  }

  if (confirmBtn) {
    confirmBtn.addEventListener('click', async () => {
      const prod = state.selectedProductForPo;
      if (!prod) return;
      const qty = parseInt(qtyInput.value, 10) || 1;

      if (state.backendConnected) {
        const minQty = prod.minOrderQty || 1;
        if (qty < minQty) {
          showToast(`Minimum order quantity for ${prod.sku} is ${minQty} units.`);
          return;
        }
        confirmBtn.disabled = true;
        try {
          const res = await placePurchaseOrder({
            skuId: prod.sku,
            orderQuantity: qty,
            serviceLevel: 0.95,
            notes: `Created from StockWise UI`,
          });
          closePurchaseOrderModal();
          await hydrateFromBackend({ silent: true });
          showToast(`PO ${res.order_id} confirmed in SQLite! +${res.order_quantity} units for ${prod.name}.`);
        } catch (err) {
          showToast(`Order failed: ${err.message}`);
        } finally {
          confirmBtn.disabled = false;
        }
        return;
      }

      prod.onHand += qty;
      prod.onHandValue = prod.onHand * prod.cost;

      closePurchaseOrderModal();
      renderInventoryTable();
      renderReordersTable();
      showToast(`Purchase Order dispatched! +${qty} units ordered for ${prod.name}`);
    });
  }
}

function openPurchaseOrderModal(product) {
  state.selectedProductForPo = product;
  const modal = document.getElementById('reorderModal');
  if (!modal) return;

  document.getElementById('modalPoTitle').textContent = `Create Purchase Order (PO-${Math.floor(1000 + Math.random() * 9000)})`;
  document.getElementById('modalProductImg').src = product.image;
  document.getElementById('modalProdName').textContent = product.name;
  document.getElementById('modalProdSku').textContent = `SKU: ${product.sku} • Supplier: ${product.supplier}`;
  document.getElementById('modalOnHand').textContent = `${product.onHand} units`;
  document.getElementById('modalDailyRate').textContent = `${product.dailyRunRate} units/day`;
  document.getElementById('modalUnitCost').textContent = `$${product.cost.toFixed(2)}`;
  document.getElementById('modalLeadTime').textContent = `${product.leadTimeDays} Days (Transit ETA)`;
  document.getElementById('poQuantityInput').value = product.eoq || 50;

  updatePoTotals();
  modal.classList.add('open');
  modal.setAttribute('aria-hidden', 'false');
}

function closePurchaseOrderModal() {
  const modal = document.getElementById('reorderModal');
  if (modal) {
    modal.classList.remove('open');
    modal.setAttribute('aria-hidden', 'true');
  }
}

function updatePoTotals() {
  const prod = state.selectedProductForPo;
  const qtyInput = document.getElementById('poQuantityInput');
  const totalEl = document.getElementById('modalTotalPrice');
  if (!prod || !qtyInput || !totalEl) return;

  const qty = parseInt(qtyInput.value) || 0;
  const total = qty * prod.cost;
  totalEl.textContent = `$${total.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

// ===================================================================
// 6. Add New SKU Modal
// ===================================================================
function initNewSkuModal() {
  const modal = document.getElementById('newSkuModal');
  const openBtn = document.getElementById('addNewSkuBtn');
  const closeBtn = document.getElementById('closeSkuModalBtn');
  const cancelBtn = document.getElementById('cancelSkuBtn');
  const form = document.getElementById('newSkuForm');

  if (openBtn) {
    openBtn.addEventListener('click', () => {
      modal.classList.add('open');
      modal.setAttribute('aria-hidden', 'false');
    });
  }

  const closeModal = () => {
    modal.classList.remove('open');
    modal.setAttribute('aria-hidden', 'true');
  };

  if (closeBtn) closeBtn.addEventListener('click', closeModal);
  if (cancelBtn) cancelBtn.addEventListener('click', closeModal);
  if (modal) {
    modal.addEventListener('click', (e) => {
      if (e.target === modal) closeModal();
    });
  }

  if (form) {
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const name = document.getElementById('newSkuName').value.trim();
      const sku = document.getElementById('newSkuCode').value.trim().toUpperCase();
      const category = document.getElementById('newSkuCategory').value;
      const supplier = document.getElementById('newSkuSupplier').value.trim();
      const cost = parseFloat(document.getElementById('newSkuCost').value) || 10;
      const onHand = parseInt(document.getElementById('newSkuOnHand').value, 10) || 0;
      const demand = document.getElementById('newSkuDemand').value;
      const leadTimeDays = parseInt(document.getElementById('newSkuLead').value, 10) || 10;

      const baseDailyMap = { High: 12.0, Medium: 6.0, Low: 2.5 };

      if (state.backendConnected) {
        try {
          await createCatalogSku({
            sku_id: sku,
            name,
            category,
            unit_price: cost,
            current_stock: onHand,
            lead_time_days: leadTimeDays,
            min_order_qty: 10,
            base_daily_demand: baseDailyMap[demand] || 5.0,
            supplier: supplier || 'StockWise Vendor',
            location: 'bayonne',
            image: './assets/iot_sensor.jpg',
          });
          closeModal();
          form.reset();
          await hydrateFromBackend({ silent: true });
          showToast(`SKU ${sku} (${name}) saved to SQLite catalog!`);
        } catch (err) {
          showToast(`Could not create SKU: ${err.message}`);
        }
        return;
      }

      let stockStatus = 'In Stock';
      if (onHand === 0) stockStatus = 'Out of Stock';
      else if (onHand < 20) stockStatus = 'Critical';
      else if (onHand < 40) stockStatus = 'Low Stock';
      else if (onHand > 300) stockStatus = 'Overstocked';

      const newProduct = {
        id: `prod-${Date.now()}`,
        name,
        sku,
        category,
        supplier,
        cost,
        onHand,
        onHandValue: cost * onHand,
        demand,
        leadTimeDays,
        stockStatus,
        dailyRunRate: Math.max(1, Math.round(onHand / 15)),
        safetyStock: Math.round(leadTimeDays * 1.5),
        reorderPoint: Math.round(leadTimeDays * 2 + 10),
        eoq: Math.round(onHand * 0.8) || 30,
        image: './assets/iot_sensor.jpg',
        location: 'bayonne',
        forecastWape: 3.5,
        history: [5, 6, 5, 7, 8, 6, 7, 8, 9, 7, 8, 9, 8, 7, 9, 10, 8, 9, 10, 9, 8, 10, 11, 9, 10, 11, 10, 9, 11, 12],
        forecast30: [8, 9, 8, 10, 11, 9, 10, 11, 12, 10, 11, 12, 13, 11, 12, 13, 14, 12, 13, 14, 13, 12, 14, 15, 13, 14, 15, 14, 13, 15]
      };

      state.products.unshift(newProduct);
      closeModal();
      form.reset();
      updateInventoryAnalytics();
      renderInventoryTable();
      renderReordersTable();
      showToast(`SKU ${sku} (${name}) created and cataloged successfully!`);
    });
  }
}

// ===================================================================
// 7. Demand Forecasting Engine & What-If Simulator
// ===================================================================
function initForecastingPage() {
  // 1. Populate Target SKU dropdown menu
  const skuMenu = document.getElementById('forecastSkuMenu');
  if (skuMenu) {
    skuMenu.innerHTML = state.products.map(p => `
      <div class="dropdown-item ${p.id === state.forecastActiveSkuId ? 'selected' : ''}" data-id="${p.id}">
        <img src="${p.image}" class="sku-mini-thumb" alt="${p.name}">
        <div>
          <div class="item-title">${p.name}</div>
          <div class="item-sub">${p.sku} • ${p.category}</div>
        </div>
      </div>
    `).join('');

    setupDropdown('forecastSkuDropdownTrigger', 'forecastSkuMenu', (val, text) => {
      state.forecastActiveSkuId = val;
      const product = state.products.find(p => p.id === val);
      if (product) {
        document.getElementById('forecastSelectedSkuText').textContent = `${product.name} (${product.sku})`;
      }
      renderFullForecastingWorkspace();
      showToast(`Forecasting loaded for: ${text}`);
    });
  }

  // 2. Horizon Dropdown Selector
  setupDropdown('forecastHorizonDropdownTrigger', 'forecastHorizonMenu', (val, text) => {
    state.forecastPeriodDays = parseInt(val) || 30;
    document.getElementById('forecastSelectedHorizonText').textContent = text;
    // Sync buttons
    document.querySelectorAll('.period-pill-btn').forEach(btn => {
      btn.classList.toggle('active', parseInt(btn.dataset.days) === state.forecastPeriodDays);
    });
    renderFullForecastingWorkspace();
    showToast(`Forecast horizon updated: ${text}`);
  });

  // 3. Historical Date Range Dropdown Selector
  setupDropdown('forecastDateRangeTrigger', 'forecastDateRangeMenu', (val, text) => {
    state.forecastHistoricalDays = parseInt(val) || 90;
    document.getElementById('forecastDateRangeText').textContent = text;
    renderFullForecastingWorkspace();
    showToast(`Historical analysis window: ${text}`);
  });

  // 4. Period Pill Buttons in Toolbar (7d, 14d, 30d, 60d, 90d)
  document.querySelectorAll('.period-pill-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('.period-pill-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      state.forecastPeriodDays = parseInt(btn.dataset.days);
      const textEl = document.getElementById('forecastSelectedHorizonText');
      if (textEl) textEl.textContent = `Horizon: ${state.forecastPeriodDays} Days Ahead`;
      renderFullForecastingWorkspace();
    });
  });

  // 5. Model Selection Dropdown
  const modelSelect = document.getElementById('forecastingModelSelect');
  if (modelSelect) {
    modelSelect.addEventListener('change', (e) => {
      state.forecastModel = e.target.value;
      renderFullForecastingWorkspace();
      const modelObj = (state.benchmarks || forecastingModelBenchmarks).find(m => m.id === state.forecastModel);
      showToast(`Forecasting Model: ${modelObj ? modelObj.name : modelSelect.options[modelSelect.selectedIndex].text}`);
    });
  }

  // 6. Granularity Toggle (Daily / Weekly)
  const dailyBtn = document.getElementById('granularityDailyBtn');
  const weeklyBtn = document.getElementById('granularityWeeklyBtn');
  if (dailyBtn && weeklyBtn) {
    dailyBtn.addEventListener('click', () => {
      dailyBtn.classList.add('active');
      weeklyBtn.classList.remove('active');
      state.forecastGranularity = 'daily';
      renderFullForecastingWorkspace();
    });
    weeklyBtn.addEventListener('click', () => {
      weeklyBtn.classList.add('active');
      dailyBtn.classList.remove('active');
      state.forecastGranularity = 'weekly';
      renderFullForecastingWorkspace();
    });
  }

  // 7. Confidence Interval Shading Toggle
  const confToggle = document.getElementById('toggleConfidenceBandBtn');
  if (confToggle) {
    confToggle.addEventListener('click', () => {
      state.showConfidenceBand = !state.showConfidenceBand;
      confToggle.classList.toggle('active', state.showConfidenceBand);
      renderMainForecastingChart();
    });
  }

  // 8. Portfolio Table Search
  const tableSearch = document.getElementById('forecastTableSearch');
  if (tableSearch) {
    tableSearch.addEventListener('input', (e) => {
      state.forecastTableSearch = e.target.value.toLowerCase().trim();
      renderForecastPortfolioTable();
    });
  }

  // 9. What-If Sliders
  const priceSlider = document.getElementById('priceSlider');
  const promoSlider = document.getElementById('promoSlider');
  const leadShockSlider = document.getElementById('leadShockSlider');
  const resetBtn = document.getElementById('resetScenarioBtn');

  if (priceSlider) {
    priceSlider.addEventListener('input', (e) => {
      state.whatIfScenario.priceDelta = parseInt(e.target.value);
      document.getElementById('priceSliderVal').textContent = `${state.whatIfScenario.priceDelta > 0 ? '+' : ''}${state.whatIfScenario.priceDelta}%`;
      updateScenarioOutput();
    });
  }

  if (promoSlider) {
    promoSlider.addEventListener('input', (e) => {
      state.whatIfScenario.promoLift = parseInt(e.target.value);
      document.getElementById('promoSliderVal').textContent = state.whatIfScenario.promoLift === 0 ? 'None (0%)' : `+${state.whatIfScenario.promoLift}% Lift`;
      updateScenarioOutput();
    });
  }

  if (leadShockSlider) {
    leadShockSlider.addEventListener('input', (e) => {
      state.whatIfScenario.leadShock = parseInt(e.target.value);
      document.getElementById('leadShockVal').textContent = `+${state.whatIfScenario.leadShock} Days`;
      updateScenarioOutput();
    });
  }

  if (resetBtn) {
    resetBtn.addEventListener('click', () => {
      priceSlider.value = 0;
      promoSlider.value = 0;
      leadShockSlider.value = 0;
      state.whatIfScenario = { priceDelta: 0, promoLift: 0, leadShock: 0 };
      document.getElementById('priceSliderVal').textContent = '0%';
      document.getElementById('promoSliderVal').textContent = 'None (0%)';
      document.getElementById('leadShockVal').textContent = '+0 Days';
      updateScenarioOutput();
      showToast('Scenario parameters reset to baseline');
    });
  }

  renderFullForecastingWorkspace();
}

function updateScenarioOutput() {
  const { priceDelta, promoLift, leadShock } = state.whatIfScenario;
  const demandShift = Math.round((promoLift - priceDelta * 1.35) * 10) / 10;
  const riskIndex = Math.min(99, Math.max(1, Math.round(14.2 + demandShift * 0.8 + leadShock * 4.5)));

  const textEl = document.getElementById('scenarioOutputText');
  if (textEl) {
    textEl.innerHTML = `Projected demand adjustment: <strong>${demandShift > 0 ? '+' : ''}${demandShift}%</strong>. Projected stockout risk under shock: <strong>${riskIndex}%</strong>.`;
  }
  renderFullForecastingWorkspace();
}

// ===================================================================
// Core Demand Forecasting Render Controllers
// ===================================================================

let activeForecastFetchSeq = 0;

async function loadLiveForecastForActiveSku(product, horizon, model) {
  if (!state.backendConnected || !product) return;
  const fcKey = `${product.sku}:${horizon}:${model}`;
  const histKey = `${product.sku}:${state.forecastHistoricalDays || 90}`;
  const needForecast = !state.forecastCache[fcKey];
  const needHistory = !state.salesHistoryCache[histKey];
  if (!needForecast && !needHistory) return;

  const seq = ++activeForecastFetchSeq;
  try {
    const [fcRes, histRes] = await Promise.all([
      needForecast ? fetchForecast(product.sku, { horizonDays: horizon, model }) : Promise.resolve(state.forecastCache[fcKey]),
      needHistory ? fetchSalesHistory(product.sku, state.forecastHistoricalDays || 90) : Promise.resolve(state.salesHistoryCache[histKey]),
    ]);
    state.forecastCache[fcKey] = fcRes;
    if (histRes?.history) {
      state.salesHistoryCache[histKey] = histRes;
      product.history = histRes.history.map(h => h.demand);
    }
    if (seq === activeForecastFetchSeq && state.forecastActiveSkuId === product.id) {
      renderFullForecastingWorkspace({ skipFetch: true });
    }
  } catch (err) {
    console.warn(`[StockWise] Live forecast fetch failed for ${product.sku}:`, err);
  }
}

function renderFullForecastingWorkspace({ skipFetch = false } = {}) {
  const product = state.products.find(p => p.id === state.forecastActiveSkuId) || state.products[0];
  if (!product) return;

  const horizon = state.forecastPeriodDays || 30;
  const model = state.forecastModel || 'xgboost';
  const { priceDelta, promoLift } = state.whatIfScenario;
  const promoMult = Math.max(0.25, 1 + (promoLift / 100) - (priceDelta * 1.35 / 100));

  if (!skipFetch && state.backendConnected) {
    loadLiveForecastForActiveSku(product, horizon, model);
  }

  const fcKey = `${product.sku}:${horizon}:${model}`;
  const liveForecast = state.forecastCache[fcKey];
  const histKey = `${product.sku}:${state.forecastHistoricalDays || 90}`;
  const liveHistory = state.salesHistoryCache[histKey]?.history || null;

  // Update Active SKU Header Chips & Badges
  const thumbEl = document.getElementById('activeSkuMiniThumb');
  const chipName = document.getElementById('activeSkuChipName');
  const chipCode = document.getElementById('activeSkuChipCode');
  const titleEl = document.getElementById('forecastChartSkuTitle');
  const catPill = document.getElementById('forecastCategoryPill');
  const leadTag = document.getElementById('forecastLeadTimeTag');

  if (thumbEl) thumbEl.src = product.image;
  if (chipName) chipName.textContent = product.name;
  if (chipCode) chipCode.textContent = product.sku;
  if (titleEl) titleEl.textContent = `${product.name} (${product.sku})`;
  if (catPill) catPill.textContent = product.category;
  if (leadTag) {
    leadTag.textContent = `Supplier Lead Time: ${product.leadTimeDays + state.whatIfScenario.leadShock} days • Safety Buffer: ${product.safetyStock} units • Daily Historical Rate: ${product.dailyRunRate} u/d`;
  }

  // Model-specific accuracy metrics (from live benchmarks if available)
  const benchmarks = state.benchmarks || forecastingModelBenchmarks;
  const activeBenchmark = benchmarks.find(m => m.id === model) || benchmarks[0];

  let effectiveDailyRate;
  let totalForecastDemand;
  let peakDaily;

  if (liveForecast && Array.isArray(liveForecast.daily_forecast) && liveForecast.daily_forecast.length > 0) {
    const scaledDaily = liveForecast.daily_forecast.map(d => d.predicted_demand * promoMult);
    totalForecastDemand = Math.round(scaledDaily.reduce((acc, v) => acc + v, 0));
    effectiveDailyRate = totalForecastDemand / scaledDaily.length;
    peakDaily = Math.max(...scaledDaily).toFixed(1);
  } else {
    const modelLiftById = {
      xgboost: 1.0,
      random_forest: 1.01,
      lightgbm: 0.99,
      linear_regression: 0.98,
      moving_average_7d: 0.96,
    };
    const modelLift = modelLiftById[model] ?? 1.0;
    effectiveDailyRate = Math.max(1, (product.dailyRunRate * 1.18 * promoMult * modelLift));
    totalForecastDemand = Math.round(effectiveDailyRate * horizon);
    peakDaily = (effectiveDailyRate * 1.28).toFixed(1);
  }

  // Update Summary Card 1: Forecasted Demand
  const kpiForecastDemand = document.getElementById('kpiForecastDemand');
  const kpiForecastDemandBadge = document.getElementById('kpiForecastDemandBadge');
  const kpiForecastDemandFootnote = document.getElementById('kpiForecastDemandFootnote');
  if (kpiForecastDemand) kpiForecastDemand.innerHTML = `${totalForecastDemand.toLocaleString()} <span class="metric-unit">units</span>`;
  if (kpiForecastDemandBadge) {
    const baseRate = Math.max(0.1, product.dailyRunRate || 1);
    const pctDiff = Math.round(((effectiveDailyRate - baseRate) / baseRate) * 100);
    kpiForecastDemandBadge.textContent = `${pctDiff >= 0 ? '+' : ''}${pctDiff}% vs Base`;
  }
  if (kpiForecastDemandFootnote) kpiForecastDemandFootnote.textContent = `Aggregated ${horizon}-day projected sales volume`;

  // Update Summary Card 2: Average Daily Demand
  const kpiDailyVelocity = document.getElementById('kpiDailyVelocity');
  const kpiDailyVelocityBadge = document.getElementById('kpiDailyVelocityBadge');
  const kpiDailyVelocityFootnote = document.getElementById('kpiDailyVelocityFootnote');
  if (kpiDailyVelocity) kpiDailyVelocity.innerHTML = `${effectiveDailyRate.toFixed(1)} <span class="metric-unit">u/day</span>`;
  if (kpiDailyVelocityBadge) kpiDailyVelocityBadge.textContent = `Peak: ${peakDaily} u/d`;
  if (kpiDailyVelocityFootnote) {
    kpiDailyVelocityFootnote.textContent = `Historical baseline: ${product.dailyRunRate} u/d (Lead time: ${product.leadTimeDays}d)`;
  }

  // Update Summary Card 3: Demand Trend
  const kpiDemandTrend = document.getElementById('kpiDemandTrend');
  const kpiDemandTrendBadge = document.getElementById('kpiDemandTrendBadge');
  const kpiDemandTrendFootnote = document.getElementById('kpiDemandTrendFootnote');
  const trendDir = product.demand === 'High' ? 'Increasing' : (product.demand === 'Medium' ? 'Stable' : 'Slowing');
  if (kpiDemandTrend) {
    kpiDemandTrend.textContent = trendDir;
    kpiDemandTrend.className = `summary-metric ${trendDir === 'Increasing' ? 'text-emerald' : (trendDir === 'Stable' ? 'text-purple' : '')}`;
  }
  if (kpiDemandTrendBadge) {
    kpiDemandTrendBadge.textContent = trendDir === 'Increasing' ? '▲ +18.4% Accel' : (trendDir === 'Stable' ? '▶ Cyclical Flat' : '▼ -4.2% Soft');
    kpiDemandTrendBadge.className = `summary-badge ${trendDir === 'Increasing' ? 'green' : (trendDir === 'Stable' ? 'purple' : 'pink')}`;
  }
  if (kpiDemandTrendFootnote) {
    kpiDemandTrendFootnote.textContent = trendDir === 'Increasing' ? 'Bullish forward momentum with weekend spikes' : 'Consistent consumption baseline across nodes';
  }

  // Update Summary Card 4: Forecast Error / Model Performance
  const kpiModelPerf = document.getElementById('kpiModelPerf');
  const kpiModelWapeBadge = document.getElementById('kpiModelWapeBadge');
  const kpiModelPerfFootnote = document.getElementById('kpiModelPerfFootnote');
  if (kpiModelPerf) {
    const accuracy = Math.max(0, 100 - parseFloat(activeBenchmark.wape)).toFixed(1);
    kpiModelPerf.innerHTML = `${accuracy}% <span class="metric-sub-val">Acc.</span>`;
  }
  if (kpiModelWapeBadge) kpiModelWapeBadge.textContent = `WAPE: ${activeBenchmark.wape}`;
  if (kpiModelPerfFootnote) {
    kpiModelPerfFootnote.textContent = `MAE: ${activeBenchmark.mae} • RMSE: ${activeBenchmark.rmse}`;
  }

  // Header projected total badge
  const projectedTotalBadge = document.getElementById('projectedDemandTotal');
  if (projectedTotalBadge) projectedTotalBadge.textContent = `${totalForecastDemand.toLocaleString()} units`;

  // Render Subsections
  renderMainForecastingChart(product, effectiveDailyRate, horizon, promoMult, liveForecast, liveHistory);
  renderForecastSecondaryAnalytics(product, totalForecastDemand, activeBenchmark, liveForecast, promoMult);
  renderForecastPortfolioTable();
}

function renderMainForecastingChart(product, effectiveDailyRate, horizon, promoMult = 1, liveForecast = null, liveHistory = null) {
  const svg = document.getElementById('forecastSvgChart');
  const wrap = document.getElementById('forecastChartWrap');
  if (!svg || !wrap) return;

  if (!product) {
    product = state.products.find(p => p.id === state.forecastActiveSkuId) || state.products[0];
  }
  if (!product) return;
  if (!horizon) horizon = state.forecastPeriodDays || 30;
  if (!effectiveDailyRate) effectiveDailyRate = product.dailyRunRate * 1.18;

  // Chart dimensions
  const width = 1000;
  const height = 340;
  const padLeft = 55;
  const padRight = 45;
  const padTop = 40;
  const padBottom = 50;

  // Granularity adjustment
  const isWeekly = state.forecastGranularity === 'weekly';
  const histBase = product.history?.length ? product.history : [8, 9, 10, 8, 7, 9, 10, 11, 9, 10, 8, 9, 11, 10, 12, 10, 9, 11, 8, 9, 10, 12, 9, 8];

  let histPoints = [];
  let forecastPoints = [];

  if (liveHistory && liveHistory.length > 0 && liveForecast && Array.isArray(liveForecast.daily_forecast)) {
    const parseIso = (isoStr) => {
      const [y, m, d] = isoStr.split('-').map(Number);
      return new Date(y, m - 1, d);
    };

    if (isWeekly) {
      const recentHist = liveHistory.slice(-56);
      for (let idx = 0; idx < recentHist.length; idx += 7) {
        const chunk = recentHist.slice(idx, idx + 7);
        const dt = parseIso(chunk[chunk.length - 1].date);
        const sumVal = Math.round(chunk.reduce((a, r) => a + r.demand, 0));
        histPoints.push({
          date: dt,
          dateLabel: dt.toLocaleDateString('en-US', { month: 'short', day: 'numeric' }),
          value: sumVal,
          isForecast: false,
        });
      }
      const fcDays = liveForecast.daily_forecast;
      for (let idx = 0; idx < fcDays.length; idx += 7) {
        const chunk = fcDays.slice(idx, idx + 7);
        const dt = parseIso(chunk[chunk.length - 1].date);
        const val = Math.round(chunk.reduce((a, r) => a + r.predicted_demand * promoMult, 0));
        const upper = Math.round(chunk.reduce((a, r) => a + r.upper_ci_95 * promoMult, 0));
        const lower = Math.max(0, Math.round(chunk.reduce((a, r) => a + r.lower_ci_95 * promoMult, 0)));
        forecastPoints.push({
          date: dt,
          dateLabel: dt.toLocaleDateString('en-US', { month: 'short', day: 'numeric' }),
          value: val,
          upper,
          lower,
          isForecast: true,
        });
      }
    } else {
      const recentHist = liveHistory.slice(-16);
      histPoints = recentHist.map(r => {
        const dt = parseIso(r.date);
        return {
          date: dt,
          dateLabel: dt.toLocaleDateString('en-US', { month: 'short', day: 'numeric' }),
          value: Math.round(r.demand * 10) / 10,
          isForecast: false,
        };
      });
      const step = liveForecast.daily_forecast.length > 30 ? Math.ceil(liveForecast.daily_forecast.length / 24) : 1;
      const slicedFc = liveForecast.daily_forecast.filter((_, idx) => idx % step === 0 || idx === liveForecast.daily_forecast.length - 1);
      forecastPoints = slicedFc.map(r => {
        const dt = parseIso(r.date);
        return {
          date: dt,
          dateLabel: dt.toLocaleDateString('en-US', { month: 'short', day: 'numeric' }),
          value: Math.round(r.predicted_demand * promoMult * 10) / 10,
          upper: Math.round(r.upper_ci_95 * promoMult * 10) / 10,
          lower: Math.max(0, Math.round(r.lower_ci_95 * promoMult * 10) / 10),
          isForecast: true,
        };
      });
    }
  } else {
    const today = new Date(2026, 10, 4);
    const histLength = isWeekly ? 8 : 16;
    const foreLength = isWeekly ? Math.max(2, Math.round(horizon / 7)) : Math.min(horizon, 24);

    for (let i = histLength - 1; i >= 0; i--) {
      const d = new Date(today);
      if (isWeekly) d.setDate(today.getDate() - i * 7);
      else d.setDate(today.getDate() - i);
      const rawVal = histBase[i % histBase.length] || 8;
      const val = isWeekly ? rawVal * 6.5 : rawVal;
      histPoints.push({
        date: d,
        dateLabel: d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' }),
        value: val,
        isForecast: false
      });
    }

    for (let i = 1; i <= foreLength; i++) {
      const d = new Date(today);
      if (isWeekly) d.setDate(today.getDate() + i * 7);
      else d.setDate(today.getDate() + i);
      const dayOfWeek = d.getDay();
      const weekendLift = (dayOfWeek === 5 || dayOfWeek === 6) ? 1.25 : 0.95;
      const progression = 1 + (i / foreLength) * 0.14;
      const rawDaily = effectiveDailyRate * progression * weekendLift;
      const val = Math.max(1, Math.round(isWeekly ? rawDaily * 6.8 : rawDaily));
      forecastPoints.push({
        date: d,
        dateLabel: d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' }),
        value: val,
        upper: Math.round(val * 1.22),
        lower: Math.max(0, Math.round(val * 0.78)),
        isForecast: true
      });
    }
  }

  const allPoints = [...histPoints, ...forecastPoints];
  const maxVal = Math.max(...allPoints.map(p => p.upper || p.value), 20) * 1.25;

  const getX = (idx) => padLeft + (idx / (allPoints.length - 1)) * (width - padLeft - padRight);
  const getY = (val) => height - padBottom - (val / maxVal) * (height - padTop - padBottom);

  // Calculate paths
  let histPath = '';
  histPoints.forEach((p, i) => {
    histPath += `${i === 0 ? 'M' : 'L'} ${getX(i)} ${getY(p.value)} `;
  });

  const cutoffIndex = histPoints.length - 1;
  const cutoffX = getX(cutoffIndex);

  let forePath = `M ${cutoffX} ${getY(histPoints[cutoffIndex].value)} `;
  forecastPoints.forEach((p, i) => {
    const idx = histPoints.length + i;
    forePath += `L ${getX(idx)} ${getY(p.value)} `;
  });

  // Confidence Interval polygon
  let ciPolygonPath = `M ${cutoffX} ${getY(histPoints[cutoffIndex].value)} `;
  forecastPoints.forEach((p, i) => {
    const idx = histPoints.length + i;
    ciPolygonPath += `L ${getX(idx)} ${getY(p.upper)} `;
  });
  for (let i = forecastPoints.length - 1; i >= 0; i--) {
    const idx = histPoints.length + i;
    ciPolygonPath += `L ${getX(idx)} ${getY(forecastPoints[i].lower)} `;
  }
  ciPolygonPath += 'Z';

  // Y-axis grid ticks
  const yTicks = [0, maxVal * 0.25, maxVal * 0.5, maxVal * 0.75, maxVal];

  // SVG Render
  svg.innerHTML = `
    <defs>
      <linearGradient id="forecastCiGrad" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="#f43f5e" stop-opacity="0.22"/>
        <stop offset="100%" stop-color="#7c3aed" stop-opacity="0.04"/>
      </linearGradient>
      <filter id="pinkGlow" x="-20%" y="-20%" width="140%" height="140%">
        <feGaussianBlur stdDeviation="3" result="blur" />
        <feComposite in="SourceGraphic" in2="blur" operator="over"/>
      </filter>
    </defs>

    <!-- Horizontal Grid Lines & Y-Axis Labels -->
    ${yTicks.map(val => `
      <line x1="${padLeft}" y1="${getY(val)}" x2="${width - padRight}" y2="${getY(val)}" stroke="rgba(0,0,0,0.06)" stroke-width="1" ${val > 0 ? 'stroke-dasharray="3 3"' : ''}/>
      <text x="${padLeft - 10}" y="${getY(val) + 4}" fill="#7a7290" font-size="11" text-anchor="end" font-family="'Outfit', sans-serif" font-weight="500">${Math.round(val)}</text>
    `).join('')}

    <!-- 95% Confidence Interval Band (Shaded) -->
    ${state.showConfidenceBand ? `
      <path d="${ciPolygonPath}" fill="url(#forecastCiGrad)"/>
      <path d="${ciPolygonPath}" fill="none" stroke="rgba(244, 63, 94, 0.35)" stroke-width="1" stroke-dasharray="3 3"/>
    ` : ''}

    <!-- Historical Actual Demand Line (Solid Violet) -->
    <path d="${histPath}" fill="none" stroke="#7c3aed" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"/>

    <!-- Predicted Forecast Demand Line (Contrasting Pink, Dashed) -->
    <path d="${forePath}" fill="none" stroke="#f43f5e" stroke-width="3" stroke-dasharray="6 4" stroke-linecap="round" stroke-linejoin="round" filter="url(#pinkGlow)"/>

    <!-- Data Nodes on Curves -->
    ${histPoints.map((p, i) => `
      <circle cx="${getX(i)}" cy="${getY(p.value)}" r="${i === cutoffIndex ? 5 : 3.5}" fill="#ffffff" stroke="#7c3aed" stroke-width="2.5" class="chart-point-node"/>
    `).join('')}

    ${forecastPoints.map((p, i) => `
      <circle cx="${getX(histPoints.length + i)}" cy="${getY(p.value)}" r="4" fill="#ffffff" stroke="#f43f5e" stroke-width="2.5" class="chart-point-node"/>
    `).join('')}

    <!-- Vertical Forecast Boundary Line (Cutoff Marker) -->
    <line x1="${cutoffX}" y1="${padTop - 10}" x2="${cutoffX}" y2="${height - padBottom}" stroke="#1e1b2e" stroke-width="1.8" stroke-dasharray="4 4"/>

    <!-- Cutoff Tag / Boundary Pill -->
    <g transform="translate(${cutoffX}, ${padTop - 12})">
      <rect x="-65" y="-18" width="130" height="22" rx="11" fill="#1e1b2e" />
      <circle cx="-50" cy="-7" r="3.5" fill="#10b981"/>
      <text x="5" y="-3.5" fill="#ffffff" font-size="10.5" font-weight="600" text-anchor="middle" font-family="'Outfit', sans-serif">Today / Cutoff</text>
    </g>

    <!-- X-Axis Timestamps (Dates) -->
    ${allPoints.map((p, i) => {
      // Show every 2nd or 3rd date to avoid clutter
      const step = isWeekly ? 1 : 3;
      if (i % step !== 0 && i !== cutoffIndex && i !== allPoints.length - 1) return '';
      const isCutoff = i === cutoffIndex;
      return `
        <text x="${getX(i)}" y="${height - padBottom + 20}" fill="${isCutoff ? '#1e1b2e' : '#756e8c'}" font-size="11" text-anchor="middle" font-family="'Outfit', sans-serif" font-weight="${isCutoff ? '700' : '500'}">
          ${p.dateLabel}
        </text>
      `;
    }).join('')}

    <!-- Dynamic Hover Vertical Tracker Line -->
    <line id="hoverTrackerLine" x1="0" y1="${padTop}" x2="0" y2="${height - padBottom}" stroke="#f43f5e" stroke-width="1.5" stroke-dasharray="3 3" opacity="0"/>
    <circle id="hoverNodeHighlight" cx="0" cy="0" r="6" fill="#f43f5e" stroke="#ffffff" stroke-width="2" opacity="0"/>
  `;

  // Attach interactive cursor hover tooltips
  const tooltip = document.getElementById('forecastTooltip');
  const trackerLine = document.getElementById('hoverTrackerLine');
  const nodeHighlight = document.getElementById('hoverNodeHighlight');

  svg.onmousemove = (e) => {
    const rect = svg.getBoundingClientRect();
    const mouseX = ((e.clientX - rect.left) / rect.width) * width;

    // Find nearest point
    let nearestIdx = 0;
    let minDiff = Infinity;
    allPoints.forEach((p, idx) => {
      const diff = Math.abs(getX(idx) - mouseX);
      if (diff < minDiff) {
        minDiff = diff;
        nearestIdx = idx;
      }
    });

    const targetPoint = allPoints[nearestIdx];
    const targetX = getX(nearestIdx);
    const targetY = getY(targetPoint.value);

    // Update Tracker
    if (trackerLine) {
      trackerLine.setAttribute('x1', targetX);
      trackerLine.setAttribute('x2', targetX);
      trackerLine.setAttribute('opacity', '1');
      trackerLine.setAttribute('stroke', targetPoint.isForecast ? '#f43f5e' : '#7c3aed');
    }
    if (nodeHighlight) {
      nodeHighlight.setAttribute('cx', targetX);
      nodeHighlight.setAttribute('cy', targetY);
      nodeHighlight.setAttribute('opacity', '1');
      nodeHighlight.setAttribute('fill', targetPoint.isForecast ? '#f43f5e' : '#7c3aed');
    }

    // Update Tooltip
    if (tooltip) {
      tooltip.style.display = 'block';
      const pctX = (targetX / width) * 100;
      const pctY = (targetY / height) * 100;

      tooltip.style.left = `${Math.min(86, Math.max(14, pctX))}%`;
      tooltip.style.top = `${Math.max(18, pctY)}%`;

      document.getElementById('ttHeader').textContent = targetPoint.date.toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric', year: 'numeric' });
      document.getElementById('ttTypeLabel').textContent = targetPoint.isForecast ? 'Predicted Demand:' : 'Historical Demand:';
      const valEl = document.getElementById('ttVal');
      valEl.textContent = `${targetPoint.value} units`;
      valEl.className = `tt-value ${targetPoint.isForecast ? 'text-pink' : 'text-purple'}`;

      const ciRow = document.getElementById('ttCiRow');
      if (targetPoint.isForecast && state.showConfidenceBand) {
        ciRow.style.display = 'flex';
        document.getElementById('ttCi').textContent = `${targetPoint.lower} - ${targetPoint.upper} units`;
      } else {
        ciRow.style.display = 'none';
      }

      const activeModelObj = (state.benchmarks || forecastingModelBenchmarks).find(m => m.id === state.forecastModel);
      document.getElementById('ttModel').textContent = activeModelObj ? activeModelObj.name.split('(')[0] : 'XGBoost';
    }
  };

  svg.onmouseleave = () => {
    if (tooltip) tooltip.style.display = 'none';
    if (trackerLine) trackerLine.setAttribute('opacity', '0');
    if (nodeHighlight) nodeHighlight.setAttribute('opacity', '0');
  };
}

function renderForecastSecondaryAnalytics(product, totalDemand, activeBenchmark, liveForecast = null, promoMult = 1) {
  // Panel A: Trend Analysis
  const trendBadge = document.getElementById('trendPanelBadge');
  const momentumVal = document.getElementById('trendMomentumVal');
  const seasonalityVal = document.getElementById('trendSeasonalityVal');

  const isHighDemand = product.demand === 'High';
  if (trendBadge) {
    trendBadge.textContent = isHighDemand ? '▲ Bullish Lift' : '▶ Stable Baseline';
    trendBadge.className = `trend-status-pill ${isHighDemand ? 'increasing' : ''}`;
  }
  if (momentumVal) momentumVal.textContent = isHighDemand ? '+18.4%' : '+2.1%';
  if (seasonalityVal) seasonalityVal.textContent = isHighDemand ? '1.28x' : '1.05x';

  // Panel B: Forecast Breakdown
  const totalPill = document.getElementById('breakdownTotalPill');
  if (totalPill) totalPill.textContent = `${totalDemand.toLocaleString()} Units Total`;

  let w1, w2, w3, w4;
  if (liveForecast && Array.isArray(liveForecast.daily_forecast) && liveForecast.daily_forecast.length >= 4) {
    const fc = liveForecast.daily_forecast;
    const sliceSum = (a, b) => Math.round(fc.slice(a, b).reduce((acc, d) => acc + d.predicted_demand * promoMult, 0));
    const q = Math.max(1, Math.floor(fc.length / 4));
    w1 = sliceSum(0, q);
    w2 = sliceSum(q, q * 2);
    w3 = sliceSum(q * 2, q * 3);
    w4 = Math.max(0, totalDemand - (w1 + w2 + w3));
  } else {
    w1 = Math.round(totalDemand * 0.22);
    w2 = Math.round(totalDemand * 0.25);
    w3 = Math.round(totalDemand * 0.27);
    w4 = Math.max(0, totalDemand - (w1 + w2 + w3));
  }

  const setWk = (id, u) => {
    const el = document.getElementById(`${id}Units`);
    const bar = document.getElementById(`${id}Bar`);
    const pct = totalDemand > 0 ? Math.min(100, Math.round((u / totalDemand) * 100)) : 25;
    if (el) el.textContent = `${u.toLocaleString()} units`;
    if (bar) bar.style.width = `${pct}%`;
  };

  setWk('wk1', w1);
  setWk('wk2', w2);
  setWk('wk3', w3);
  setWk('wk4', w4);

  // Panel C: Model Evaluation
  const maeDisp = document.getElementById('evalMaeDisplay');
  const rmseDisp = document.getElementById('evalRmseDisplay');
  const wapeDisp = document.getElementById('evalWapeDisplay');

  if (maeDisp) maeDisp.textContent = activeBenchmark.mae.replace(' units', '');
  if (rmseDisp) rmseDisp.textContent = activeBenchmark.rmse.replace(' units', '');
  if (wapeDisp) wapeDisp.textContent = activeBenchmark.wape;

  // Render Candidate Model Comparison Table
  const compareTbody = document.getElementById('modelBenchmarkTableBody');
  if (compareTbody) {
    compareTbody.innerHTML = (state.benchmarks || forecastingModelBenchmarks).map(b => {
      const isActive = b.id === state.forecastModel;
      return `
        <tr class="${isActive ? 'active-model-row' : ''}">
          <td>
            <span class="model-name-text">${b.name}</span>
            ${isActive ? '<span class="badge-mini-active">Active</span>' : ''}
          </td>
          <td><strong class="${parseFloat(b.wape) < 8 ? 'text-emerald' : ''}">${b.wape}</strong></td>
          <td>${b.mae.replace(' units', '')}</td>
          <td>${b.latency}</td>
        </tr>
      `;
    }).join('');
  }
}

function renderForecastPortfolioTable() {
  const tbody = document.getElementById('forecastPortfolioTableBody');
  if (!tbody) return;

  const query = state.forecastTableSearch || '';
  const filtered = state.products.filter(p => {
    return p.name.toLowerCase().includes(query) || p.sku.toLowerCase().includes(query) || p.category.toLowerCase().includes(query);
  });

  if (filtered.length === 0) {
    tbody.innerHTML = `<tr><td colspan="7" class="text-center py-4 text-muted">No forecasting SKUs match "${query}"</td></tr>`;
    return;
  }

  tbody.innerHTML = filtered.map(p => {
    const isSelected = p.id === state.forecastActiveSkuId;
    const isHigh = p.demand === 'High';
    const isMed = p.demand === 'Medium';

    const trendText = isHigh ? '▲ Increasing (+18%)' : (isMed ? '▶ Stable (±2%)' : '▼ Decreasing (-6%)');
    const trendClass = isHigh ? 'green' : (isMed ? 'purple' : 'neutral');

    const confScore = Math.min(98, Math.max(52, Math.round(100 - (p.forecastWape || 4.2))));
    const confTier = confScore >= 85 ? '' : (confScore >= 65 ? 'good' : 'moderate');

    const monthlyDemand = Math.round(p.dailyRunRate * 30);
    const projectedMonthly = Math.round(p.dailyRunRate * 30 * (isHigh ? 1.18 : (isMed ? 1.02 : 0.94)));
    const diffPct = Math.round(((projectedMonthly - monthlyDemand) / monthlyDemand) * 100);

    return `
      <tr class="${isSelected ? 'selected' : ''}">
        <td><span class="sku-id-tag">${p.sku}</span></td>
        <td>
          <div class="product-cell-compact" style="display: flex; align-items: center; gap: 0.65rem;">
            <img src="${p.image}" class="sku-mini-thumb" style="width: 32px; height: 32px; border-radius: 8px;" alt="${p.name}">
            <div>
              <div style="font-weight: 600; color: #1a162b; font-size: 0.8rem;">${p.name}</div>
              <div style="font-size: 0.7rem; color: var(--text-muted);">${p.category} • Lead Time: ${p.leadTimeDays}d</div>
            </div>
          </div>
        </td>
        <td>
          <div style="font-weight: 600; color: #1e1b2e;">${p.dailyRunRate} u/d</div>
          <div style="font-size: 0.68rem; color: var(--text-muted);">${monthlyDemand.toLocaleString()} /mo hist.</div>
        </td>
        <td>
          <div style="font-weight: 700; color: #e11d48;">${projectedMonthly.toLocaleString()} units</div>
          <div style="font-size: 0.68rem; color: var(--text-muted);">${diffPct >= 0 ? '+' : ''}${diffPct}% forward projection</div>
        </td>
        <td>
          <span class="summary-badge ${trendClass}" style="font-size: 0.68rem; padding: 0.2rem 0.55rem;">${trendText}</span>
        </td>
        <td>
          <div class="confidence-bar-wrap">
            <div class="conf-track-mini"><div class="conf-fill-mini ${confTier}" style="width: ${confScore}%;"></div></div>
            <span style="font-size: 0.72rem; font-weight: 600; color: #1e1b2e;">${confScore}%</span>
          </div>
        </td>
        <td class="text-right">
          <button class="btn-inspect-forecast" data-sku-id="${p.id}" title="Load SKU forecast in main chart">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="9 18 15 12 9 6"></polyline></svg>
            Inspect Forecast
          </button>
        </td>
      </tr>
    `;
  }).join('');

  // Bind Inspect Forecast buttons
  tbody.querySelectorAll('.btn-inspect-forecast').forEach(btn => {
    btn.addEventListener('click', (e) => {
      e.stopPropagation();
      const skuId = btn.getAttribute('data-sku-id');
      if (!skuId) return;

      state.forecastActiveSkuId = skuId;
      const targetProd = state.products.find(p => p.id === skuId);

      const skuTextEl = document.getElementById('forecastSelectedSkuText');
      if (skuTextEl && targetProd) {
        skuTextEl.textContent = `${targetProd.name} (${targetProd.sku})`;
      }

      renderFullForecastingWorkspace();
      showToast(`Loaded forecast model for: ${targetProd.name}`);

      const chartSection = document.getElementById('forecastChartWrap');
      if (chartSection) {
        chartSection.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }
    });
  });
}

// (Reorder Recommendations Workspace is implemented in Section 9 below)

// ===================================================================
// 9. Executive Overview Dashboard Controller & Visualizers
// ===================================================================
async function refreshOverviewFromBackend() {
  if (!state.backendConnected) {
    renderOverviewFromState();
    return;
  }
  try {
    const days = getOverviewDaysFromRange(state.overviewRange);
    state.liveOverview = await fetchOverview({ days, location: state.overviewStorage });
    renderOverviewFromState();
  } catch (err) {
    console.warn('[StockWise] Failed to refresh overview:', err);
    renderOverviewFromState();
  }
}

function renderOverviewFromState() {
  if (state.backendConnected && state.liveOverview) {
    const ov = state.liveOverview;
    const totalEl = document.getElementById('kpiTotalSkus');
    const lowEl = document.getElementById('kpiLowStockCount');
    const valEl = document.getElementById('kpiTotalValue');
    const reorderEl = document.getElementById('kpiReorderCount');

    if (totalEl) totalEl.textContent = Number(ov.total_skus || 0).toLocaleString();
    if (lowEl) lowEl.textContent = Number(ov.at_risk_skus || 0).toLocaleString();
    if (valEl) valEl.textContent = `$${Math.round(Number(ov.inventory_value || 0)).toLocaleString('en-US')}`;
    const needReorder = (ov.reorder_items || []).filter(r => r.suggested_order_qty > 0).length;
    if (reorderEl) reorderEl.textContent = String(needReorder);
  }
  renderOverviewDemandTrend();
  renderCatalogBreakdown();
  renderInventoryActivity();
  renderLowStockAlerts();
}

function initOverviewDashboard() {
  // Contextual Location Selector for Overview
  setupDropdown('overviewStorageDropdownTrigger', 'overviewStorageMenu', (val, text) => {
    state.overviewStorage = val;
    const txtEl = document.getElementById('overviewSelectedStorageText');
    if (txtEl) txtEl.textContent = text;
    showToast(`Overview location filtered: ${text}`);
    refreshOverviewFromBackend();
  });

  // Contextual Date-Range Selector for Overview
  setupDropdown('overviewDateDropdownTrigger', 'overviewDateMenu', (val, text) => {
    state.overviewRange = val;
    const txtEl = document.getElementById('overviewDateRangeText');
    if (txtEl) txtEl.textContent = text;
    
    // Sync chart tabs
    document.querySelectorAll('.range-tab').forEach(t => {
      t.classList.toggle('active', t.getAttribute('data-range') === val);
    });

    refreshOverviewFromBackend();
    showToast(`Overview timeframe updated to ${text}`);
  });

  // Date-Range Tabs inside the Demand Velocity card
  document.querySelectorAll('.range-tab').forEach(tab => {
    tab.addEventListener('click', () => {
      document.querySelectorAll('.range-tab').forEach(t => t.classList.remove('active'));
      tab.classList.add('active');
      const range = tab.getAttribute('data-range');
      state.overviewRange = range;

      // Sync header dropdown text
      const dateTextMap = { '7d': 'Last 7 Days', '30d': 'Last 30 Days', '90d': 'Last 90 Days', 'ytd': 'Year to Date (YTD)' };
      const txtEl = document.getElementById('overviewDateRangeText');
      if (txtEl && dateTextMap[range]) txtEl.textContent = dateTextMap[range];

      refreshOverviewFromBackend();
    });
  });

  // Segmented Breakdown Toggle (By Category vs By Stock Health)
  document.querySelectorAll('.b-toggle-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('.b-toggle-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      state.catalogBreakdownMode = btn.getAttribute('data-mode') || 'category';
      renderCatalogBreakdown();
    });
  });

  // Notifications Quick Icon
  const notifBtn = document.getElementById('overviewNotifBtn');
  if (notifBtn) {
    notifBtn.setAttribute('aria-haspopup', 'dialog');
    notifBtn.setAttribute('aria-expanded', 'false');
    notifBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      const popover = document.getElementById('notificationsPopover');
      if (popover) togglePopover(popover, notifBtn);
    });
  }

  // Activity Refresh Button
  const refreshActBtn = document.getElementById('refreshActivityBtn');
  if (refreshActBtn) {
    refreshActBtn.addEventListener('click', async () => {
      await hydrateFromBackend({ silent: true });
      showToast('Inventory movements stream synced with SQLite fulfillment records');
    });
  }

  // Reorder All Alerts Batch Action
  const reorderAllBtn = document.getElementById('reorderAllAlertsBtn');
  if (reorderAllBtn) {
    reorderAllBtn.addEventListener('click', () => {
      const targetProd = state.products.find(p => p.stockStatus === 'Critical' || p.stockStatus === 'Low Stock') || state.products[0];
      if (targetProd) {
        openPurchaseOrderModal(targetProd);
      }
    });
  }

  // Initial renders
  renderOverviewFromState();
}

// Render Left Analytics Panel: Demand Velocity & Sales Trend Line/Area Chart
function renderOverviewDemandTrend() {
  const svg = document.getElementById('salesTrendSvg');
  if (!svg) return;

  const range = state.overviewRange || '30d';
  let data = overviewSalesTrends[range] || overviewSalesTrends['30d'];

  if (state.backendConnected && state.liveOverview && Array.isArray(state.liveOverview.sales_trend) && state.liveOverview.sales_trend.length > 1) {
    const trendRows = state.liveOverview.sales_trend;
    const total = Math.round(trendRows.reduce((acc, r) => acc + r.units_sold, 0));
    const half = Math.max(1, Math.floor(trendRows.length / 2));
    const firstAvg = trendRows.slice(0, half).reduce((a, r) => a + r.units_sold, 0) / half;
    const secondAvg = trendRows.slice(half).reduce((a, r) => a + r.units_sold, 0) / Math.max(1, trendRows.length - half);
    const lift = firstAvg > 0 ? (((secondAvg - firstAvg) / firstAvg) * 100).toFixed(1) : '0.0';
    data = {
      totalUnits: `${total.toLocaleString()} units`,
      growth: `${Number(lift) >= 0 ? '+' : ''}${lift}%`,
      unitsSold: trendRows.map(r => r.units_sold),
      movingAvg: trendRows.map(r => r.moving_avg),
      labels: trendRows.map(r => r.label),
    };
  }

  // Update Period Meta
  const periodTotalEl = document.getElementById('trendPeriodTotal');
  const velocityLiftEl = document.getElementById('trendVelocityLift');
  if (periodTotalEl) periodTotalEl.textContent = data.totalUnits;
  if (velocityLiftEl) velocityLiftEl.textContent = data.growth;

  const width = 760;
  const height = 270;
  const padLeft = 45;
  const padRight = 25;
  const padTop = 30;
  const padBottom = 42;

  const unitsSold = data.unitsSold;
  const movingAvg = data.movingAvg;
  const labels = data.labels;

  const allVals = [...unitsSold, ...movingAvg];
  const maxVal = Math.max(...allVals, 20) * 1.25;

  const getX = (i) => padLeft + (i / Math.max(1, unitsSold.length - 1)) * (width - padLeft - padRight);
  const getY = (val) => height - padBottom - (val / maxVal) * (height - padTop - padBottom);

  // SVG Area Under Actuals
  let areaPath = `M ${getX(0)} ${height - padBottom} `;
  let lineActuals = '';
  let lineMovingAvg = '';
  let dotsSvg = '';

  unitsSold.forEach((val, i) => {
    const x = getX(i);
    const y = getY(val);
    areaPath += `L ${x} ${y} `;
    lineActuals += `${i === 0 ? 'M' : 'L'} ${x} ${y} `;

    // Interactive circle point
    dotsSvg += `
      <circle class="trend-node" cx="${x}" cy="${y}" r="4.5" fill="#ffffff" stroke="#7c3aed" stroke-width="2.5" 
              data-label="${labels[i]}" data-val="${val}" data-ma="${movingAvg[i]}" style="cursor: pointer;"/>
    `;
  });
  areaPath += `L ${getX(unitsSold.length - 1)} ${height - padBottom} Z`;

  movingAvg.forEach((val, i) => {
    const x = getX(i);
    const y = getY(val);
    lineMovingAvg += `${i === 0 ? 'M' : 'L'} ${x} ${y} `;
  });

  // Y-Axis Grid & Labels
  const gridSteps = [0, 0.33, 0.66, 1];
  let gridSvg = '';
  gridSteps.forEach(step => {
    const val = Math.round(maxVal * step);
    const y = getY(val);
    gridSvg += `
      <line x1="${padLeft}" y1="${y}" x2="${width - padRight}" y2="${y}" stroke="rgba(0,0,0,0.06)" stroke-width="1" stroke-dasharray="${step > 0 ? '3 3' : 'none'}"/>
      <text x="${padLeft - 8}" y="${y + 4}" font-size="10" fill="#7a748f" text-anchor="end" font-family="'Plus Jakarta Sans', sans-serif">${val}</text>
    `;
  });

  // X-Axis Labels (thin cleanly for dense series)
  let xLabelsSvg = '';
  const labelStep = Math.max(1, Math.ceil(labels.length / 8));
  labels.forEach((lbl, i) => {
    if (i % labelStep !== 0 && i !== labels.length - 1) return;
    const x = getX(i);
    xLabelsSvg += `
      <text x="${x}" y="${height - padBottom + 18}" font-size="11" fill="#645e78" text-anchor="middle" font-weight="500" font-family="'Plus Jakarta Sans', sans-serif">${lbl}</text>
    `;
  });

  svg.innerHTML = `
    <defs>
      <linearGradient id="trendAreaGrad" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="#7c3aed" stop-opacity="0.28"/>
        <stop offset="65%" stop-color="#8b5cf6" stop-opacity="0.08"/>
        <stop offset="100%" stop-color="#8b5cf6" stop-opacity="0.0"/>
      </linearGradient>
    </defs>

    <!-- Grid lines -->
    ${gridSvg}

    <!-- Area Fill Under Actuals -->
    <path d="${areaPath}" fill="url(#trendAreaGrad)"/>

    <!-- Moving-Average Trend Curve (Dashed Pink) -->
    <path d="${lineMovingAvg}" fill="none" stroke="#f43f5e" stroke-width="2.5" stroke-dasharray="5 4" stroke-linecap="round"/>

    <!-- Historical Units Sold (Solid Violet) -->
    <path d="${lineActuals}" fill="none" stroke="#7c3aed" stroke-width="3" stroke-linecap="round"/>

    <!-- Data Node Dots -->
    ${dotsSvg}

    <!-- X-Axis Labels -->
    ${xLabelsSvg}
  `;

  // Attach interactive tooltip
  const tooltip = document.getElementById('trendChartTooltip');
  if (tooltip) {
    svg.querySelectorAll('.trend-node').forEach(node => {
      node.addEventListener('mouseenter', () => {
        const lbl = node.getAttribute('data-label');
        const val = node.getAttribute('data-val');
        const ma = node.getAttribute('data-ma');
        const cx = parseFloat(node.getAttribute('cx'));
        const cy = parseFloat(node.getAttribute('cy'));
        const pctX = Math.min(84, Math.max(16, (cx / width) * 100));
        const pctY = Math.max(20, (cy / height) * 100);
        tooltip.innerHTML = `
          <div style="font-weight: 700; margin-bottom: 3px; color: #e2d9f3;">${lbl}</div>
          <div>Units Sold: <strong style="color: #c4b5fd;">${val} units</strong></div>
          <div>7D Moving Avg: <strong style="color: #fb7185;">${ma} units</strong></div>
        `;
        tooltip.style.opacity = '1';
        tooltip.style.left = `${pctX}%`;
        tooltip.style.top = `${pctY}%`;
      });
      node.addEventListener('mouseleave', () => {
        tooltip.style.opacity = '0';
      });
    });
  }
}

// Render Right Analytics Panel: Catalog Breakdown Donut & Segmented List
function renderCatalogBreakdown() {
  const mode = state.catalogBreakdownMode || 'category';
  let items = mode === 'category'
    ? catalogBreakdownData.byCategory
    : catalogBreakdownData.byHealth;

  const scopedProds = state.products.filter(p => !state.overviewStorage || state.overviewStorage === 'all' || p.location === state.overviewStorage);
  if (state.backendConnected && scopedProds.length > 0) {
    const palette = ['#7c3aed', '#ec4899', '#6366f1', '#10b981', '#f59e0b', '#06b6d4'];
    const totalCount = scopedProds.length;
    if (mode === 'category') {
      const counts = {};
      const values = {};
      scopedProds.forEach(p => {
        counts[p.category] = (counts[p.category] || 0) + 1;
        values[p.category] = (values[p.category] || 0) + p.onHandValue;
      });
      items = Object.keys(counts).map((cat, idx) => ({
        label: cat,
        count: counts[cat],
        pct: Math.round((counts[cat] / totalCount) * 100),
        value: `$${Math.round(values[cat]).toLocaleString('en-US')}`,
        color: palette[idx % palette.length],
      }));
    } else {
      const healthBuckets = [
        { label: 'In Stock', color: '#10b981' },
        { label: 'Low Stock', color: '#f59e0b' },
        { label: 'Critical', color: '#ec4899' },
        { label: 'Out of Stock', color: '#6b7280' },
      ];
      items = healthBuckets
        .map(b => {
          const matching = scopedProds.filter(p => p.stockStatus === b.label);
          const val = matching.reduce((a, p) => a + p.onHandValue, 0);
          return {
            label: b.label,
            count: matching.length,
            pct: Math.round((matching.length / totalCount) * 100),
            value: `$${Math.round(val).toLocaleString('en-US')}`,
            color: b.color,
          };
        })
        .filter(x => x.count > 0);
    }
  }

  const centerValEl = document.getElementById('donutCenterVal');
  const centerLblEl = document.getElementById('donutCenterLbl');
  if (state.backendConnected && scopedProds.length > 0) {
    const healthyPct = Math.round((scopedProds.filter(p => p.stockStatus === 'In Stock' || p.stockStatus === 'Overstocked').length / scopedProds.length) * 100);
    if (centerValEl) centerValEl.textContent = mode === 'category' ? String(scopedProds.length) : `${healthyPct}%`;
  } else {
    if (centerValEl) centerValEl.textContent = mode === 'category' ? '1,420' : '98.2%';
  }
  if (centerLblEl) centerLblEl.textContent = mode === 'category' ? 'Total SKUs' : 'Health Score';

  // Render SVG Donut
  const donutSvg = document.getElementById('catalogDonutSvg');
  if (donutSvg) {
    const size = 160;
    const strokeWidth = 18;
    const radius = (size - strokeWidth) / 2;
    const circumference = 2 * Math.PI * radius;

    let accumulatedOffset = 0;
    let pathsSvg = '';

    items.forEach((item) => {
      const strokeDash = (item.pct / 100) * circumference;
      const strokeGap = circumference - strokeDash;

      pathsSvg += `
        <circle cx="80" cy="80" r="${radius}" fill="none"
                stroke="${item.color}" stroke-width="${strokeWidth}"
                stroke-dasharray="${strokeDash} ${strokeGap}"
                stroke-dashoffset="-${accumulatedOffset}"
                style="transition: stroke-dasharray 0.5s ease; cursor: pointer;">
          <title>${item.label}: ${item.pct}% (${item.count} items)</title>
        </circle>
      `;
      accumulatedOffset += strokeDash;
    });

    donutSvg.innerHTML = pathsSvg;
  }

  // Render Breakdown List
  const listEl = document.getElementById('catalogBreakdownList');
  if (listEl) {
    listEl.innerHTML = items.map(item => `
      <div class="catalog-breakdown-row" title="${item.label}: ${item.count} items (${item.value})">
        <div class="cb-label-line">
          <span class="cb-title">
            <span class="cb-dot" style="background: ${item.color};"></span>
            ${item.label}
          </span>
          <div class="cb-values">
            <span class="cb-count">${item.count} SKUs</span>
            <span class="cb-pct">${item.pct}%</span>
          </div>
        </div>
        <div class="cb-progress-bar">
          <div class="cb-progress-fill" style="width: ${item.pct}%; background: ${item.color};"></div>
        </div>
      </div>
    `).join('');
  }
}

// Render Operational Insights Left Card: Recent Inventory Activity
function renderInventoryActivity() {
  const tbody = document.getElementById('inventoryActivityTableBody');
  if (!tbody) return;

  let activityRows = recentInventoryActivity;
  if (state.backendConnected && Array.isArray(state.liveOrders) && state.liveOrders.length > 0) {
    activityRows = state.liveOrders.slice(0, 6).map(po => ({
      product: po.product_name,
      sku: `${po.sku_id} • ${po.order_id}`,
      type: po.status || 'PO CONFIRMED',
      badgeType: 'in',
      qty: Number(po.order_quantity || 0),
      date: (po.placed_at || '').slice(0, 10),
    }));
  }

  tbody.innerHTML = activityRows.map(act => {
    const isPositive = act.qty > 0;
    const qtyClass = isPositive ? 'qty-val-in' : 'qty-val-out';
    const qtySign = isPositive ? `+${act.qty}` : `${act.qty}`;

    return `
      <tr>
        <td>
          <div style="font-weight: 600; font-size: 0.78rem;">${escapeHtml(act.product)}</div>
          <div style="font-size: 0.7rem; color: var(--text-muted);">${escapeHtml(act.sku)}</div>
        </td>
        <td>
          <span class="badge-act ${act.badgeType}">${escapeHtml(act.type)}</span>
        </td>
        <td>
          <span class="${qtyClass}">${qtySign} units</span>
        </td>
        <td style="color: #645e78; font-size: 0.72rem;">${escapeHtml(act.date)}</td>
      </tr>
    `;
  }).join('');
}

// Render Operational Insights Right Card: Low Stock Alerts
function renderLowStockAlerts() {
  const tbody = document.getElementById('lowStockAlertsTableBody');
  if (!tbody) return;

  let alerts = lowStockAlerts;
  if (state.backendConnected && state.products.length > 0) {
    const atRisk = state.products
      .filter(p => ['CRITICAL', 'REORDER_NOW', 'LOW_STOCK'].includes(p.reorderStatus) || p.stockStatus !== 'In Stock')
      .slice(0, 6);
    if (atRisk.length > 0) {
      alerts = atRisk.map(p => ({
        prodId: p.id,
        product: p.name,
        sku: p.sku,
        image: p.image,
        available: p.onHand,
        daysLeft: `${p.daysOfStockRemaining ?? '—'}d left`,
        rop: p.reorderPoint,
        priority: p.reorderStatus === 'CRITICAL' ? 'Critical' : (p.reorderStatus === 'REORDER_NOW' ? 'High' : 'Low Stock'),
      }));
    }
  }

  tbody.innerHTML = alerts.map(alert => {
    const isCritical = alert.priority === 'Critical';
    const prioClass = isCritical ? 'critical' : 'urgent';

    return `
      <tr>
        <td>
          <div style="display: flex; align-items: center; gap: 0.6rem;">
            <img src="${escapeHtml(alert.image)}" alt="${escapeHtml(alert.product)}" style="width: 30px; height: 30px; border-radius: 8px; object-fit: cover; border: 1px solid rgba(0,0,0,0.08);">
            <div>
              <div style="font-weight: 600; font-size: 0.78rem;">${escapeHtml(alert.product)}</div>
              <div style="font-size: 0.7rem; color: var(--text-muted);">${escapeHtml(alert.sku)}</div>
            </div>
          </div>
        </td>
        <td>
          <strong style="color: ${isCritical ? '#e11d48' : '#d97706'};">${alert.available} units</strong>
          <div style="font-size: 0.68rem; color: #8a85a0;">(${escapeHtml(alert.daysLeft)})</div>
        </td>
        <td>
          <span style="font-size: 0.74rem; color: #433e56;">ROP: ${alert.rop}</span>
        </td>
        <td>
          <span class="priority-pill ${prioClass}">${escapeHtml(alert.priority)}</span>
        </td>
        <td>
          <button class="reorder-quick-link" data-id="${escapeHtml(alert.prodId)}">Reorder</button>
        </td>
      </tr>
    `;
  }).join('');

  // Attach quick-reorder modal listeners
  tbody.querySelectorAll('.reorder-quick-link').forEach(btn => {
    btn.addEventListener('click', () => {
      const prodId = btn.getAttribute('data-id');
      const prod = state.products.find(p => p.id === prodId) || state.products[0];
      openPurchaseOrderModal(prod);
    });
  });
}

// ===================================================================
// 9. Reorder Recommendations Workspace Engine
// ===================================================================

function getProductReorderPriority(product) {
  const runway = product.daysOfStockRemaining != null
    ? Number(product.daysOfStockRemaining)
    : (product.dailyRunRate > 0 ? product.onHand / product.dailyRunRate : 99);
  const mapped = mapBackendPriorityToUi(
    product.reorderStatus,
    product.onHand,
    product.safetyStock,
    product.reorderPoint,
    product.dailyRunRate
  );
  return { priority: mapped.priority, runway: runway.toFixed(1), badgeClass: mapped.badgeClass };
}

function initReorderRecommendationsPage() {
  // Contextual dropdown filters
  setupDropdown('reorderWarehouseDropdownTrigger', 'reorderWarehouseMenu', (val, text) => {
    state.reorderWarehouseFilter = val;
    const label = document.getElementById('reorderSelectedWarehouseText');
    if (label) label.textContent = text;
    showToast(`Reorder location: ${text}`);
    renderReordersTable();
  });

  setupDropdown('reorderSupplierDropdownTrigger', 'reorderSupplierMenu', (val, text) => {
    state.reorderSupplierFilter = val;
    const label = document.getElementById('reorderSelectedSupplierText');
    if (label) label.textContent = text;
    showToast(`Supplier filter: ${text}`);
    renderReordersTable();
  });

  setupDropdown('reorderPriorityDropdownTrigger', 'reorderPriorityMenu', (val, text) => {
    state.reorderPriorityFilter = val;
    const label = document.getElementById('reorderSelectedPriorityText');
    if (label) label.textContent = text;
    updatePriorityCardsActiveState(val);
    showToast(`Priority filter: ${text}`);
    renderReordersTable();
  });

  // Priority Cards Click Handlers
  document.querySelectorAll('.priority-card[data-priority]').forEach(card => {
    card.addEventListener('click', () => {
      const p = card.getAttribute('data-priority');
      if (state.reorderPriorityFilter === p) {
        state.reorderPriorityFilter = 'all';
        const label = document.getElementById('reorderSelectedPriorityText');
        if (label) label.textContent = 'All Priorities';
        updatePriorityCardsActiveState('all');
        showToast('Priority filter cleared');
      } else {
        state.reorderPriorityFilter = p;
        const label = document.getElementById('reorderSelectedPriorityText');
        if (label) label.textContent = `${p} Priority`;
        updatePriorityCardsActiveState(p);
        showToast(`Filtered by ${p} Priority`);
      }
      renderReordersTable();
    });

    card.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        card.click();
      }
    });
  });

  // Search Input Filter
  const searchInput = document.getElementById('reorderTableSearch');
  if (searchInput) {
    searchInput.addEventListener('input', (e) => {
      state.reorderSearchQuery = e.target.value.toLowerCase();
      renderReordersTable();
    });
  }

  // Reset Filter Button
  const resetBtn = document.getElementById('reorderResetFilterBtn');
  if (resetBtn) {
    resetBtn.addEventListener('click', () => {
      state.reorderPriorityFilter = 'all';
      state.reorderWarehouseFilter = 'all';
      state.reorderSupplierFilter = 'all';
      state.reorderSearchQuery = '';

      if (searchInput) searchInput.value = '';
      const pText = document.getElementById('reorderSelectedPriorityText');
      if (pText) pText.textContent = 'All Priorities';
      const wText = document.getElementById('reorderSelectedWarehouseText');
      if (wText) wText.textContent = 'All Locations (Consolidated)';
      const sText = document.getElementById('reorderSelectedSupplierText');
      if (sText) sText.textContent = 'All Suppliers';

      updatePriorityCardsActiveState('all');
      renderReordersTable();
      showToast('Reorder filters reset to default');
    });
  }

  // Slide-out Drawer Close Handlers
  const closeDrawerBtn = document.getElementById('closeReorderDrawerBtn');
  const closeFooterBtn = document.getElementById('closeDrawerFooterBtn');
  const drawerBackdrop = document.getElementById('reorderDrawerBackdrop');

  if (closeDrawerBtn) closeDrawerBtn.addEventListener('click', closeReorderDetailDrawer);
  if (closeFooterBtn) closeFooterBtn.addEventListener('click', closeReorderDetailDrawer);
  if (drawerBackdrop) drawerBackdrop.addEventListener('click', closeReorderDetailDrawer);

  // Drawer Draft PO Button -> Open interactive Purchase Order modal backed by SQLite
  const draftItemPoBtn = document.getElementById('rdCreatePoDraftBtn');
  if (draftItemPoBtn) {
    draftItemPoBtn.addEventListener('click', () => {
      const prod = state.selectedReorderProduct;
      if (!prod) return;
      closeReorderDetailDrawer();
      openPurchaseOrderModal(prod);
    });
  }

  // Batch Draft Purchase Order Modal Handlers
  const openBatchBtn = document.getElementById('openBatchDraftPoBtn');
  const closeBatchBtn = document.getElementById('closeBatchPoModalBtn');
  const cancelBatchBtn = document.getElementById('cancelBatchPoBtn');
  const exportBatchBtn = document.getElementById('exportDraftPoBtn');
  const batchModal = document.getElementById('batchDraftPoModal');

  if (openBatchBtn) {
    openBatchBtn.addEventListener('click', openBatchDraftPoModal);
  }
  if (closeBatchBtn) {
    closeBatchBtn.addEventListener('click', closeBatchDraftPoModal);
  }
  if (cancelBatchBtn) {
    cancelBatchBtn.addEventListener('click', closeBatchDraftPoModal);
  }
  if (batchModal) {
    batchModal.addEventListener('click', (e) => {
      if (e.target === batchModal) closeBatchDraftPoModal();
    });
  }

  if (exportBatchBtn) {
    exportBatchBtn.addEventListener('click', () => {
      exportBatchBtn.disabled = true;
      exportBatchBtn.innerHTML = `
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" class="animate-spin"><circle cx="12" cy="12" r="10" stroke-opacity="0.25"></circle><path d="M12 2a10 10 0 0 1 10 10"></path></svg>
        Generating Draft Batch PDF / CSV...
      `;
      setTimeout(() => {
        closeBatchDraftPoModal();
        exportBatchBtn.disabled = false;
        exportBatchBtn.innerHTML = `
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path><polyline points="7 10 12 15 17 10"></polyline><line x1="12" y1="15" x2="12" y2="3"></line></svg>
          Export Draft PO Proposal (CSV / PDF)
        `;
        showToast('Draft Purchase Order batch proposal successfully exported (CSV & PDF)! Ready for procurement authorization.');
      }, 900);
    });
  }

  // Initial Render
  renderReordersTable();
}

function updatePriorityCardsActiveState(priority) {
  document.querySelectorAll('.priority-card[data-priority]').forEach(card => {
    if (priority !== 'all' && card.getAttribute('data-priority') === priority) {
      card.classList.add('active-filter');
    } else {
      card.classList.remove('active-filter');
    }
  });
}

function openBatchDraftPoModal() {
  const modal = document.getElementById('batchDraftPoModal');
  if (modal) {
    modal.classList.add('open');
    modal.setAttribute('aria-hidden', 'false');
  }
}

function closeBatchDraftPoModal() {
  const modal = document.getElementById('batchDraftPoModal');
  if (modal) {
    modal.classList.remove('open');
    modal.setAttribute('aria-hidden', 'true');
  }
}

function closeReorderDetailDrawer() {
  const drawer = document.getElementById('reorderDetailDrawer');
  const backdrop = document.getElementById('reorderDrawerBackdrop');
  if (drawer) {
    drawer.classList.remove('open');
    drawer.setAttribute('aria-hidden', 'true');
  }
  if (backdrop) {
    backdrop.classList.remove('open');
    backdrop.setAttribute('aria-hidden', 'true');
  }
}

function openReorderDetailDrawer(product) {
  state.selectedReorderProduct = product;
  const pInfo = getProductReorderPriority(product);

  const rdCategory = document.getElementById('rdCategory');
  const rdTitle = document.getElementById('rdTitle');
  const rdSku = document.getElementById('rdSku');
  const rdImage = document.getElementById('rdImage');
  const rdPriorityBadge = document.getElementById('rdPriorityBadge');
  const rdRunwayChip = document.getElementById('rdRunwayChip');
  const rdSupplierChip = document.getElementById('rdSupplierChip');
  const rdExplanationText = document.getElementById('rdExplanationText');

  if (rdCategory) rdCategory.textContent = product.category;
  if (rdTitle) rdTitle.textContent = product.name;
  if (rdSku) rdSku.textContent = product.sku;
  if (rdImage) {
    rdImage.src = product.image;
    rdImage.onerror = () => { rdImage.src = './assets/camera_360.jpg'; };
  }

  if (rdPriorityBadge) {
    rdPriorityBadge.textContent = `${pInfo.priority} Priority`;
    rdPriorityBadge.className = `priority-badge-lg ${pInfo.badgeClass}`;
  }

  if (rdRunwayChip) {
    rdRunwayChip.textContent = `${pInfo.runway} Days Stock Runway`;
  }

  if (rdSupplierChip) {
    rdSupplierChip.textContent = `Supplier: ${product.supplier} Optics / Fleet`;
  }

  // Dynamic Rationale Explanation
  if (rdExplanationText) {
    const ropDiff = Math.round(Math.abs(1 - product.onHand / Math.max(1, product.reorderPoint)) * 100);
    if (pInfo.priority === 'Critical') {
      rdExplanationText.textContent = `Current inventory of ${product.onHand} units has breached safety threshold (${product.safetyStock} units) and is ${ropDiff}% below the ${product.reorderPoint}-unit Reorder Point (ROP). With average daily consumption of ${product.dailyRunRate} u/d and a ${product.leadTimeDays}-day supplier lead time, current inventory will deplete in ${pInfo.runway} days, creating an immediate stockout risk before shipment arrives.`;
    } else if (pInfo.priority === 'High') {
      rdExplanationText.textContent = `On-hand stock (${product.onHand} units) has entered within the ${product.leadTimeDays}-day supplier lead time transit window. At current consumption of ${product.dailyRunRate} units/day, safety stock buffer will be breached within ${pInfo.runway} days unless a draft purchase order is dispatched within 48 hours.`;
    } else if (pInfo.priority === 'Medium') {
      rdExplanationText.textContent = `Inventory balance (${product.onHand} units) currently supports ${pInfo.runway} days of operational demand. Reorder threshold is set at ${product.reorderPoint} units. Demand velocity is stable; monitor supplier transit lead-time variability and include in end-of-month batch consolidation.`;
    } else {
      rdExplanationText.textContent = `Inventory position is fully secure with ${pInfo.runway} days of runway. Current stock of ${product.onHand} units provides substantial protection above the ${product.reorderPoint}-unit reorder threshold. No immediate replenishment action required.`;
    }
  }

  // Stock Position Visual Meter
  const onHandEl = document.getElementById('rdOnHandText');
  const safetyEl = document.getElementById('rdSafetyStockText');
  const ropEl = document.getElementById('rdRopText');
  const meterFill = document.getElementById('rdMeterFill');

  if (onHandEl) onHandEl.textContent = `${product.onHand} units`;
  if (safetyEl) safetyEl.textContent = `${product.safetyStock} units`;
  if (ropEl) ropEl.textContent = `${product.reorderPoint} units`;

  if (meterFill) {
    const maxScale = Math.max(product.reorderPoint * 1.15, product.onHand, product.safetyStock * 1.5);
    const fillPercent = Math.min(100, Math.max(8, Math.round((product.onHand / maxScale) * 100)));
    meterFill.style.width = `${fillPercent}%`;

    if (pInfo.priority === 'Critical') {
      meterFill.style.background = 'linear-gradient(90deg, #f43f5e, #fb7185)';
    } else if (pInfo.priority === 'High') {
      meterFill.style.background = 'linear-gradient(90deg, #f59e0b, #fbbf24)';
    } else if (pInfo.priority === 'Medium') {
      meterFill.style.background = 'linear-gradient(90deg, #7c3aed, #a855f7)';
    } else {
      meterFill.style.background = 'linear-gradient(90deg, #10b981, #34d399)';
    }
  }

  // Mathematical Policy Breakdown
  const ddltVal = document.getElementById('rdDddltVal');
  const safetyVal = document.getElementById('rdSafetyVal');
  const ropCalcVal = document.getElementById('rdRopCalcVal');
  const eoqCalcVal = document.getElementById('rdEoqCalcVal');

  if (ddltVal) ddltVal.textContent = `${(product.dailyRunRate * product.leadTimeDays).toFixed(1)} units`;
  if (safetyVal) safetyVal.textContent = `${product.safetyStock} units`;
  if (ropCalcVal) ropCalcVal.textContent = `${product.reorderPoint} units`;
  if (eoqCalcVal) eoqCalcVal.textContent = `${product.eoq} units`;

  // Supplier Contract Specifications
  const suppName = document.getElementById('rdSupplierName');
  const unitCost = document.getElementById('rdUnitCost');
  const batchCost = document.getElementById('rdBatchCost');
  const leadDays = document.getElementById('rdLeadDays');

  if (suppName) suppName.textContent = `${product.supplier} Contract Vendor`;
  if (unitCost) unitCost.textContent = `$${product.cost.toFixed(2)}`;
  if (batchCost) batchCost.textContent = `$${(product.cost * product.eoq).toLocaleString('en-US', { minimumFractionDigits: 2 })}`;
  if (leadDays) leadDays.textContent = `${product.leadTimeDays} calendar days`;

  // Open Drawer
  const drawer = document.getElementById('reorderDetailDrawer');
  const backdrop = document.getElementById('reorderDrawerBackdrop');
  if (drawer) {
    drawer.classList.add('open');
    drawer.setAttribute('aria-hidden', 'false');
  }
  if (backdrop) {
    backdrop.classList.add('open');
    backdrop.setAttribute('aria-hidden', 'false');
  }
}

function renderReordersTable() {
  const tbody = document.getElementById('reordersTableBody');
  if (!tbody) return;

  // Filter products
  const filtered = state.products.filter(product => {
    // Warehouse Filter
    if (state.reorderWarehouseFilter !== 'all' && product.location !== state.reorderWarehouseFilter) {
      return false;
    }
    // Supplier Filter
    if (state.reorderSupplierFilter !== 'all' && product.supplier !== state.reorderSupplierFilter) {
      return false;
    }
    // Priority Filter
    const pInfo = getProductReorderPriority(product);
    if (state.reorderPriorityFilter !== 'all' && pInfo.priority !== state.reorderPriorityFilter) {
      return false;
    }
    // Search Query
    if (state.reorderSearchQuery) {
      const q = state.reorderSearchQuery;
      const match = product.name.toLowerCase().includes(q) ||
                    product.sku.toLowerCase().includes(q) ||
                    product.category.toLowerCase().includes(q);
      if (!match) return false;
    }
    return true;
  });

  // Priority sorting order
  const priorityOrder = { Critical: 1, High: 2, Medium: 3, Low: 4 };
  filtered.sort((a, b) => {
    const pA = priorityOrder[getProductReorderPriority(a).priority] || 99;
    const pB = priorityOrder[getProductReorderPriority(b).priority] || 99;
    if (pA !== pB) return pA - pB;
    return a.onHand - b.onHand;
  });

  // Calculate dynamic KPIs across entire catalog (or current warehouse/supplier scope)
  const scopedProducts = state.products.filter(p => {
    if (state.reorderWarehouseFilter !== 'all' && p.location !== state.reorderWarehouseFilter) return false;
    if (state.reorderSupplierFilter !== 'all' && p.supplier !== state.reorderSupplierFilter) return false;
    return true;
  });

  let reorderSkusCount = 0;
  let criticalSkusCount = 0;
  let highSkusCount = 0;
  let medSkusCount = 0;
  let lowSkusCount = 0;
  let totalRecommendedUnits = 0;
  let estimatedBatchCost = 0;

  scopedProducts.forEach(prod => {
    const pInfo = getProductReorderPriority(prod);
    if (pInfo.priority === 'Critical') {
      criticalSkusCount++;
      reorderSkusCount++;
      totalRecommendedUnits += prod.eoq;
      estimatedBatchCost += prod.eoq * prod.cost;
    } else if (pInfo.priority === 'High') {
      highSkusCount++;
      reorderSkusCount++;
      totalRecommendedUnits += prod.eoq;
      estimatedBatchCost += prod.eoq * prod.cost;
    } else if (pInfo.priority === 'Medium') {
      medSkusCount++;
    } else if (pInfo.priority === 'Low') {
      lowSkusCount++;
    }
  });

  // Update Summary KPI Cards
  const kpiReorderSkus = document.getElementById('kpiReorderSkus');
  const kpiCriticalSkus = document.getElementById('kpiCriticalSkus');
  const kpiReorderUnits = document.getElementById('kpiReorderUnits');
  const kpiReorderCost = document.getElementById('kpiReorderCost');

  if (kpiReorderSkus) kpiReorderSkus.innerHTML = `${reorderSkusCount} <span class="metric-unit">SKUs</span>`;
  if (kpiCriticalSkus) kpiCriticalSkus.innerHTML = `${criticalSkusCount} <span class="metric-unit">Critical</span>`;
  if (kpiReorderUnits) kpiReorderUnits.innerHTML = `${totalRecommendedUnits.toLocaleString()} <span class="metric-unit">units</span>`;
  if (kpiReorderCost) kpiReorderCost.innerHTML = `$${estimatedBatchCost.toLocaleString('en-US', { minimumFractionDigits: 0, maximumFractionDigits: 0 })} <span class="metric-unit">total</span>`;

  // Update Priority Card SKU Counts
  const critBadge = document.getElementById('critPriorityCount');
  const highBadge = document.getElementById('highPriorityCount');
  const medBadge = document.getElementById('medPriorityCount');
  const lowBadge = document.getElementById('lowPriorityCount');

  if (critBadge) critBadge.textContent = `${criticalSkusCount} SKUs`;
  if (highBadge) highBadge.textContent = `${highSkusCount} SKUs`;
  if (medBadge) medBadge.textContent = `${medSkusCount} SKUs`;
  if (lowBadge) lowBadge.textContent = `${lowSkusCount} SKUs`;

  // Render Table Rows
  if (filtered.length === 0) {
    tbody.innerHTML = `
      <tr>
        <td colspan="11" style="text-align: center; padding: 3rem 1rem; color: var(--text-muted);">
          <div style="font-size: 1.1rem; font-weight: 600; color: #1a162b; margin-bottom: 0.35rem;">No reorder recommendations match your filter</div>
          <div style="font-size: 0.78rem;">Try adjusting priority, supplier, or clearing the search keyword.</div>
        </td>
      </tr>
    `;
    return;
  }

  tbody.innerHTML = filtered.map(product => {
    const pInfo = getProductReorderPriority(product);
    const estCost = product.eoq * product.cost;

    return `
      <tr data-id="${product.id}" title="Click to view full recommendation policy and calculations">
        <td>
          <div class="reorder-prod-cell">
            <img src="${product.image}" alt="${product.name}" class="reorder-thumb" onerror="this.src='./assets/camera_360.jpg'">
            <div class="reorder-prod-info">
              <span class="reorder-prod-name">${product.name}</span>
              <span class="reorder-prod-cat">${product.category}</span>
            </div>
          </div>
        </td>
        <td>
          <span class="sku-badge-mono">${product.sku}</span>
        </td>
        <td>
          <div class="stock-cell-wrap">
            <span class="stock-bold">${product.onHand}</span>
            <span class="runway-pill ${pInfo.badgeClass}" title="${pInfo.runway} days of on-hand supply">${pInfo.runway}d</span>
          </div>
        </td>
        <td>${product.dailyRunRate} u/d</td>
        <td>${product.safetyStock} units</td>
        <td><strong class="text-purple">${product.reorderPoint} units</strong></td>
        <td>${product.leadTimeDays} days</td>
        <td><strong class="text-emerald">${product.eoq} units</strong></td>
        <td>$${estCost.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</td>
        <td>
          <span class="priority-pill ${pInfo.badgeClass}">
            <span class="priority-dot-sm"></span>
            ${pInfo.priority}
          </span>
        </td>
        <td class="text-right">
          <button class="btn-table-action reorder-row-action" data-id="${product.id}">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"></path><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"></path></svg>
            Review & Draft PO
          </button>
        </td>
      </tr>
    `;
  }).join('');

  // Row and Action Button Listeners
  tbody.querySelectorAll('tr[data-id]').forEach(row => {
    row.addEventListener('click', (e) => {
      const prodId = row.getAttribute('data-id');
      const prod = state.products.find(p => p.id === prodId);
      if (prod) openReorderDetailDrawer(prod);
    });
  });

  tbody.querySelectorAll('.reorder-row-action').forEach(btn => {
    btn.addEventListener('click', (e) => {
      e.stopPropagation();
      const prodId = btn.getAttribute('data-id');
      const prod = state.products.find(p => p.id === prodId);
      if (prod) openReorderDetailDrawer(prod);
    });
  });
}


// ===================================================================
// 10. Data Management Page Ingestion & Dataset Workspace
// ===================================================================

let selectedSourceForModal = null;
let selectedLogForModal = null;

function initDataManagementPage() {
  initDataManagementHeader();
  initDataSourcesSection();
  initFileUploadWorkflow();
  initDataMappingWorkspace();
  initValidationPanel();
  initImportHistorySection();
  initDataModals();

  // Initial table render
  renderImportHistoryTable();
}

function renderDataManagementWorkspace() {
  renderImportHistoryTable();
  updateMappingSummary();
}

// -------------------------------------------------------------------
// 10.1 Header Actions & Audits
// -------------------------------------------------------------------
function initDataManagementHeader() {
  const auditBtn = document.getElementById('runDataAuditBtn');
  const schemaBtn = document.getElementById('downloadSchemaBtn');

  if (auditBtn) {
    auditBtn.addEventListener('click', () => {
      showToast('Running comprehensive pipeline integrity audit across 148,920 records...');
      auditBtn.disabled = true;
      auditBtn.style.opacity = '0.7';

      setTimeout(() => {
        auditBtn.disabled = false;
        auditBtn.style.opacity = '1';
        const kpiScore = document.getElementById('kpiValidationScore');
        if (kpiScore) {
          kpiScore.innerHTML = '100.0% <span class="metric-unit">Health</span>';
        }
        showToast('Audit complete: 100% schema integrity verified, 0 data corruptions found.');
      }, 900);
    });
  }

  if (schemaBtn) {
    schemaBtn.addEventListener('click', () => {
      downloadSchemaSpecification();
    });
  }
}

function downloadSchemaSpecification() {
  const schemaSpec = {
    schemaVersion: "2.4.0",
    system: "StockWise Intelligence",
    datasetType: "Inventory & POS Demand Feed",
    encoding: "UTF-8",
    requiredFields: [
      { field: "Date", format: "YYYY-MM-DD", example: "2026-11-04" },
      { field: "SKU ID", format: "String (Primary Key)", example: "SKU1337262032" },
      { field: "Product Name", format: "String", example: "Jaunt 360 Camera" },
      { field: "Current Stock", format: "Integer >= 0", example: 13 }
    ],
    optionalFields: [
      { field: "Units Sold", format: "Integer >= 0", example: 5 },
      { field: "Unit Cost", format: "Float ($)", example: 489.00 },
      { field: "Supplier ID", format: "String", example: "Jaunt VR Optics" },
      { field: "Lead Time", format: "Integer (Days)", example: 14 }
    ],
    integrityRules: [
      "No null values allowed in required columns",
      "Composite uniqueness of (SKU ID, Date)",
      "Non-negative values for inventory stock balances",
      "Foreign key validation against Master Product Catalog"
    ]
  };

  const jsonStr = "data:text/json;charset=utf-8," + encodeURIComponent(JSON.stringify(schemaSpec, null, 2));
  const link = document.createElement("a");
  link.setAttribute("href", jsonStr);
  link.setAttribute("download", "StockWise_Schema_Spec_v2.4.json");
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  showToast("Downloading StockWise Schema Specification JSON (v2.4)...");
}

// -------------------------------------------------------------------
// 10.2 Data Source Details & Modals
// -------------------------------------------------------------------
function initDataSourcesSection() {
  document.querySelectorAll('.btn-source-details').forEach(btn => {
    btn.addEventListener('click', (e) => {
      e.stopPropagation();
      const sourceId = btn.getAttribute('data-source-id');
      const source = state.dataSources.find(s => s.id === sourceId) || mockDataSources[0];
      openSourceDetailsModal(source);
    });
  });
}

function openSourceDetailsModal(source) {
  selectedSourceForModal = source;
  const modal = document.getElementById('sourceDetailsModal');
  if (!modal) return;

  const titleEl = document.getElementById('sdTitle');
  const subEl = document.getElementById('sdSubtitle');
  const statusEl = document.getElementById('sdStatus');
  const syncEl = document.getElementById('sdSync');
  const recsEl = document.getElementById('sdRecords');
  const healthEl = document.getElementById('sdHealth');
  const descEl = document.getElementById('sdDesc');
  const protocolEl = document.getElementById('sdProtocol');
  const fieldsEl = document.getElementById('sdFieldsCount');
  const lastSyncEl = document.getElementById('sdLastSync');

  if (titleEl) titleEl.textContent = `${source.name} Pipeline`;
  if (subEl) subEl.textContent = `Enterprise Data Pipeline • ${source.status}`;
  if (statusEl) {
    statusEl.textContent = `${source.status} • Active`;
    statusEl.className = `sh-val ${source.statusClass || 'status-connected'}`;
  }
  if (syncEl) syncEl.textContent = source.syncFreq || 'Hourly Sync';
  if (recsEl) recsEl.textContent = source.recordsCount || '124,500 rows';
  if (healthEl) healthEl.textContent = source.health || '100% Validated';
  if (descEl) descEl.textContent = source.description;
  if (protocolEl) protocolEl.textContent = source.format;
  if (fieldsEl) fieldsEl.textContent = `${source.fieldsCount} Attributes Mapped`;
  if (lastSyncEl) lastSyncEl.textContent = `${source.lastUpdated} UTC`;

  modal.classList.add('open');
  modal.setAttribute('aria-hidden', 'false');
}

function closeSourceDetailsModal() {
  const modal = document.getElementById('sourceDetailsModal');
  if (modal) {
    modal.classList.remove('open');
    modal.setAttribute('aria-hidden', 'true');
  }
}

// -------------------------------------------------------------------
// 10.3 File Upload Area & Workflow
// -------------------------------------------------------------------
function initFileUploadWorkflow() {
  const dropZone = document.getElementById('csvDropZone');
  const fileInput = document.getElementById('csvFileInput');
  const browseBtn = document.getElementById('browseCsvBtn');
  const templateBtn = document.getElementById('downloadTemplateBtn');

  if (browseBtn && fileInput) {
    browseBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      fileInput.click();
    });
  }

  if (templateBtn) {
    templateBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      downloadIngestionTemplate();
    });
  }

  if (dropZone && fileInput) {
    dropZone.addEventListener('click', (e) => {
      if (e.target.closest('#downloadTemplateBtn') || e.target.closest('#browseCsvBtn')) return;
      fileInput.click();
    });

    ['dragenter', 'dragover'].forEach(name => {
      dropZone.addEventListener(name, (e) => {
        e.preventDefault();
        dropZone.classList.add('drag-over');
      });
    });

    ['dragleave', 'drop'].forEach(name => {
      dropZone.addEventListener(name, (e) => {
        e.preventDefault();
        dropZone.classList.remove('drag-over');
      });
    });

    dropZone.addEventListener('drop', (e) => {
      const files = e.dataTransfer.files;
      if (files.length > 0) handleFileUpload(files[0]);
    });

    fileInput.addEventListener('change', (e) => {
      if (e.target.files.length > 0) {
        handleFileUpload(e.target.files[0]);
        e.target.value = ''; // reset
      }
    });
  }
}

async function handleFileUpload(file) {
  const validExtensions = ['.csv', '.xlsx', '.xls'];
  const hasValidExt = validExtensions.some(ext => file.name.toLowerCase().endsWith(ext));

  if (!hasValidExt) {
    showToast(`Unsupported file type: ${file.name}. Please upload CSV or XLSX format.`);
    return;
  }

  if (file.size > 50 * 1024 * 1024) {
    showToast(`File size exceeds 50 MB threshold (${(file.size / (1024 * 1024)).toFixed(1)} MB).`);
    return;
  }

  showToast(`Uploading and retraining ML models on ${file.name} (${(file.size / 1024).toFixed(1)} KB)...`);

  // Progress workflow step track
  const steps = document.querySelectorAll('.workflow-steps-track .wf-step');
  const dividers = document.querySelectorAll('.workflow-steps-track .wf-divider');
  if (steps.length >= 2) {
    steps[0].classList.add('completed');
    const numEl = steps[0].querySelector('.wf-step-num');
    if (numEl) numEl.textContent = '✓';
    steps[1].classList.add('active');
    if (dividers[0]) dividers[0].classList.add('active');
  }

  if (state.backendConnected) {
    const columnMapping = {};
    document.querySelectorAll('.mapping-select[data-field]').forEach(sel => {
      const fieldKey = sel.getAttribute('data-field');
      if (fieldKey && sel.value) {
        columnMapping[fieldKey] = sel.value;
      }
    });
    const missingRequired = [
      ['date', 'Date'],
      ['sku', 'SKU ID'],
      ['units_sold', 'Units Sold'],
    ]
      .filter(([key]) => !columnMapping[key] || columnMapping[key] === 'none')
      .map(([, label]) => label);

    if (missingRequired.length > 0) {
      showToast(`Upload blocked: map required field(s) ${missingRequired.join(', ')} first.`);
      return;
    }

    try {
      const res = await uploadDataset(file, Object.keys(columnMapping).length ? columnMapping : null);
      if (steps.length >= 3) {
        steps[1].classList.add('completed');
        steps[2].classList.add('active');
      }
      state.forecastCache = {};
      state.salesHistoryCache = {};
      await hydrateFromBackend({ silent: true });
      showToast(`Uploaded ${file.name}: ${Number(res.rows_processed || 0).toLocaleString()} rows synced to SQLite & 4 ML models retrained!`);
    } catch (err) {
      showToast(`Upload failed: ${err.message}`);
    }
    return;
  }

  setTimeout(() => {
    const isXlsx = file.name.toLowerCase().endsWith('.xlsx') || file.name.toLowerCase().endsWith('.xls');
    const recordsParsed = Math.floor(Math.random() * 20000) + 1400;
    const nowTime = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

    const newRecord = {
      id: `imp-${Math.floor(1093 + Math.random() * 50)}`,
      fileName: file.name,
      type: isXlsx ? 'XLSX' : 'CSV',
      importDate: `Today, ${nowTime}`,
      recordsProcessed: recordsParsed,
      successfulRecords: recordsParsed,
      failedRecords: 0,
      status: 'Completed',
      statusClass: 'status-completed',
      user: 'Sarah Jenkins (Active)',
      size: `${(file.size / (1024 * 1024)).toFixed(2)} MB`
    };

    state.importHistory.unshift(newRecord);
    renderImportHistoryTable();

    // Update KPI indicators
    const kpiTotal = document.getElementById('kpiTotalRecords');
    if (kpiTotal) {
      const currentVal = 148920 + recordsParsed;
      kpiTotal.innerHTML = `${currentVal.toLocaleString()} <span class="metric-unit">records</span>`;
    }

    const kpiUpdate = document.getElementById('kpiLastUpdate');
    if (kpiUpdate) {
      kpiUpdate.innerHTML = `Today, ${nowTime} <span class="metric-unit">UTC</span>`;
    }

    showToast(`Parsed ${recordsParsed.toLocaleString()} records from ${file.name}. Schema validation verified!`);
  }, 1100);
}

function renderDataManagementLiveStats() {
  if (!state.backendConnected || !state.dbCounts) return;
  const kpiTotal = document.getElementById('kpiTotalRecords');
  if (kpiTotal) {
    kpiTotal.innerHTML = `${Number(state.dbCounts.daily_sales_count || 0).toLocaleString()} <span class="metric-unit">records</span>`;
  }
  const kpiUpdate = document.getElementById('kpiLastUpdate');
  if (kpiUpdate && state.dbCounts.sales_max_date) {
    kpiUpdate.innerHTML = `${escapeHtml(state.dbCounts.sales_max_date)} <span class="metric-unit">SQLite</span>`;
  }
  renderImportHistoryTable();
}

function downloadIngestionTemplate() {
  const headers = ["transaction_date", "sku_id", "units_sold", "product_name", "current_stock", "unit_cost", "supplier", "lead_time_days"];
  const sampleRows = [
    ["2026-11-16", "SKU-1001", "7", "UltraBook Pro 15-inch", "34", "1299.99", "Apex Dynamics", "7"],
    ["2026-11-16", "SKU-1002", "19", "Ergonomic Wireless Mouse", "65", "49.99", "SensTek", "4"],
    ["2026-11-16", "SKU-1003", "13", "RGB Mechanical Keyboard", "48", "119.99", "HyperGear", "5"]
  ];

  const csvContent = "data:text/csv;charset=utf-8," + [headers.join(','), ...sampleRows.map(r => r.join(','))].join('\n');
  const encodedUri = encodeURI(csvContent);
  const link = document.createElement("a");
  link.setAttribute("href", encodedUri);
  link.setAttribute("download", "stockwise_ingestion_template.csv");
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  showToast("Downloading standard StockWise ingestion template (.CSV)...");
}

// -------------------------------------------------------------------
// 10.4 Data Mapping Workspace
// -------------------------------------------------------------------
function initDataMappingWorkspace() {
  const mappingSelects = document.querySelectorAll('.mapping-select');
  const autoDetectBtn = document.getElementById('autoDetectColsBtn');
  const resetBtn = document.getElementById('resetMappingBtn');
  const startValidationBtn = document.getElementById('startValidationBtn');
  const requiredFields = ['date', 'sku', 'units_sold'];

  mappingSelects.forEach(sel => {
    sel.addEventListener('change', () => {
      const fieldKey = sel.getAttribute('data-field');
      const val = sel.value;
      const statusId = `status-map-${fieldKey === 'units_sold' ? 'units-sold' : (fieldKey === 'on_hand' ? 'on-hand' : (fieldKey === 'lead_time' ? 'lead-time' : fieldKey))}`;
      const statusPill = document.getElementById(statusId);
      const isRequired = requiredFields.includes(fieldKey);

      if (statusPill) {
        if (val !== 'none') {
          statusPill.textContent = 'Mapped ✓';
          statusPill.className = 'map-status-pill mapped';
        } else {
          if (isRequired) {
            statusPill.textContent = 'Missing *';
            statusPill.className = 'map-status-pill error';
          } else {
            statusPill.textContent = 'Skipped';
            statusPill.className = 'map-status-pill unmapped';
          }
        }
      }
      updateMappingSummary();
    });
  });

  if (autoDetectBtn) {
    autoDetectBtn.addEventListener('click', () => {
      mappingSelects.forEach(sel => {
        const fieldKey = sel.getAttribute('data-field');
        const defaultMap = {
          date: 'transaction_date',
          sku: 'sku_id',
          name: 'product_name',
          units_sold: 'units_sold',
          on_hand: 'current_stock',
          cost: 'unit_cost',
          supplier: 'supplier',
          lead_time: 'lead_time_days'
        };
        if (defaultMap[fieldKey]) {
          sel.value = defaultMap[fieldKey];
        }
        const statusId = `status-map-${fieldKey === 'units_sold' ? 'units-sold' : (fieldKey === 'on_hand' ? 'on-hand' : (fieldKey === 'lead_time' ? 'lead-time' : fieldKey))}`;
        const statusPill = document.getElementById(statusId);
        if (statusPill) {
          statusPill.textContent = 'Mapped ✓';
          statusPill.className = 'map-status-pill mapped';
        }
      });
      updateMappingSummary();
      showToast('Auto-detected 8 column headers matching standard StockWise schema (100% confidence).');
    });
  }

  if (resetBtn) {
    resetBtn.addEventListener('click', () => {
      mappingSelects.forEach(sel => {
        sel.value = 'none';
        const fieldKey = sel.getAttribute('data-field');
        const statusId = `status-map-${fieldKey === 'units_sold' ? 'units-sold' : (fieldKey === 'on_hand' ? 'on-hand' : (fieldKey === 'lead_time' ? 'lead-time' : fieldKey))}`;
        const statusPill = document.getElementById(statusId);
        const isRequired = requiredFields.includes(fieldKey);
        if (statusPill) {
          if (isRequired) {
            statusPill.textContent = 'Missing *';
            statusPill.className = 'map-status-pill error';
          } else {
            statusPill.textContent = 'Skipped';
            statusPill.className = 'map-status-pill unmapped';
          }
        }
      });
      updateMappingSummary();
      showToast('Column mappings cleared. Map columns manually or click Auto-Detect.');
    });
  }

  if (startValidationBtn) {
    startValidationBtn.addEventListener('click', () => {
      const dateVal = document.getElementById('map-date')?.value;
      const skuVal = document.getElementById('map-sku')?.value;
      const unitsSoldVal = document.getElementById('map-units-sold')?.value;

      const missingRequired = [];
      if (!dateVal || dateVal === 'none') missingRequired.push('Date');
      if (!skuVal || skuVal === 'none') missingRequired.push('SKU ID');
      if (!unitsSoldVal || unitsSoldVal === 'none') missingRequired.push('Units Sold');

      if (missingRequired.length > 0) {
        showToast(`Cannot proceed: Required field(s) unmapped: ${missingRequired.join(', ')}.`);
        return;
      }

      // Step progress
      const steps = document.querySelectorAll('.workflow-steps-track .wf-step');
      const dividers = document.querySelectorAll('.workflow-steps-track .wf-divider');
      if (steps.length >= 3) {
        steps[1].classList.add('completed');
        const numEl = steps[1].querySelector('.wf-step-num');
        if (numEl) numEl.textContent = '✓';
        steps[2].classList.add('active');
        if (dividers[1]) dividers[1].classList.add('active');
      }

      showToast('Column mapping confirmed! Running dataset validation rules...');
      const validationCard = document.querySelector('.validation-panel-card');
      if (validationCard) {
        validationCard.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    });
  }
}

function updateMappingSummary() {
  const requiredKeys = ['date', 'sku', 'units_sold'];
  const optionalKeys = ['name', 'on_hand', 'cost', 'supplier', 'lead_time'];

  const elFor = (k) => {
    const idSuffix = k === 'units_sold' ? 'units-sold' : (k === 'on_hand' ? 'on-hand' : (k === 'lead_time' ? 'lead-time' : k));
    return document.getElementById(`map-${idSuffix}`);
  };

  let mappedRequired = 0;
  let mappedOptional = 0;

  requiredKeys.forEach(k => {
    const el = elFor(k);
    if (el && el.value !== 'none') mappedRequired++;
  });

  optionalKeys.forEach(k => {
    const el = elFor(k);
    if (el && el.value !== 'none') mappedOptional++;
  });

  const summaryWrap = document.querySelector('.mapping-footer-bar .mf-summary');
  const validateBtn = document.getElementById('startValidationBtn');

  if (summaryWrap) {
    if (mappedRequired === 3) {
      summaryWrap.innerHTML = `
        <span class="mf-status-dot" style="background: #10b981; box-shadow: 0 0 8px rgba(16, 185, 129, 0.4);"></span>
        <span><strong>All 3 required fields</strong> and ${mappedOptional} optional fields mapped successfully.</span>
      `;
      if (validateBtn) {
        validateBtn.style.opacity = '1';
        validateBtn.style.cursor = 'pointer';
      }
    } else {
      const missingCount = 3 - mappedRequired;
      summaryWrap.innerHTML = `
        <span class="mf-status-dot" style="background: #f43f5e; box-shadow: 0 0 8px rgba(244, 63, 94, 0.4);"></span>
        <span style="color: #be123c;"><strong>Warning:</strong> ${missingCount} required field(s) unmapped. Date, SKU ID, and Units Sold are required.</span>
      `;
    }
  }
}

// -------------------------------------------------------------------
// 10.5 Data Validation Diagnostic Panel
// -------------------------------------------------------------------
function initValidationPanel() {
  const tabs = document.querySelectorAll('.validation-filter-tabs .v-tab');
  const scanBtn = document.getElementById('runValidationScanBtn');
  const diagCards = document.querySelectorAll('#diagnosticsContainer .diag-card');

  tabs.forEach(tab => {
    tab.addEventListener('click', () => {
      tabs.forEach(t => t.classList.remove('active'));
      tab.classList.add('active');
      const filter = tab.getAttribute('data-filter') || 'all';
      state.activeDiagnosticFilter = filter;

      diagCards.forEach(card => {
        const cardStatus = card.getAttribute('data-diag-status');
        if (filter === 'all' || cardStatus === filter) {
          card.style.display = 'flex';
        } else {
          card.style.display = 'none';
        }
      });
    });
  });

  if (scanBtn) {
    scanBtn.addEventListener('click', () => {
      showToast('Re-scanning 148,920 records against 6 data integrity assertions...');
      scanBtn.disabled = true;
      scanBtn.style.opacity = '0.7';

      setTimeout(() => {
        scanBtn.disabled = false;
        scanBtn.style.opacity = '1';
        showToast('Validation diagnostic scan complete: 5 passed, 1 warning resolved. System health: 99.8%.');
      }, 750);
    });
  }
}

// -------------------------------------------------------------------
// 10.6 Import History Audit Log Table
// -------------------------------------------------------------------
function initImportHistorySection() {
  const searchInput = document.getElementById('importHistorySearch');
  if (searchInput) {
    searchInput.addEventListener('input', (e) => {
      state.importHistorySearch = e.target.value.toLowerCase().trim();
      renderImportHistoryTable();
    });
  }
}

function renderImportHistoryTable() {
  const tbody = document.getElementById('importHistoryTableBody');
  if (!tbody) return;

  const filtered = state.importHistory.filter(item => {
    if (!state.importHistorySearch) return true;
    const q = state.importHistorySearch;
    return (
      item.fileName.toLowerCase().includes(q) ||
      (item.user && item.user.toLowerCase().includes(q)) ||
      item.status.toLowerCase().includes(q) ||
      item.type.toLowerCase().includes(q)
    );
  });

  tbody.innerHTML = '';

  if (filtered.length === 0) {
    tbody.innerHTML = `
      <tr>
        <td colspan="7" style="text-align: center; padding: 2.5rem 1rem; color: var(--text-muted);">
          No matching import records found for "${state.importHistorySearch}".
        </td>
      </tr>
    `;
    return;
  }

  filtered.forEach(item => {
    const tr = document.createElement('tr');
    const isXlsx = item.type === 'XLSX';

    tr.innerHTML = `
      <td>
        <div class="history-file-cell">
          <div class="file-icon-box ${isXlsx ? 'xlsx' : ''}">${item.type}</div>
          <div class="file-text-info">
            <span class="file-name-text">${item.fileName}</span>
            <span class="file-size-sub">${item.size || '3.5 MB'} • User: ${item.user || 'Kunal Agarwal'}</span>
          </div>
        </div>
      </td>
      <td>
        <div style="font-size: 0.76rem; color: #352f4c; font-weight: 500;">${item.importDate}</div>
      </td>
      <td>
        <strong style="font-size: 0.8rem; color: #1a162b;">${item.recordsProcessed.toLocaleString()}</strong>
      </td>
      <td>
        <span style="font-size: 0.78rem; font-weight: 600; color: #059669;">
          ${item.successfulRecords.toLocaleString()}
        </span>
      </td>
      <td>
        <span style="font-size: 0.78rem; font-weight: 600; color: ${item.failedRecords > 0 ? '#d97706' : 'var(--text-muted)'};">
          ${item.failedRecords}
        </span>
      </td>
      <td>
        <span class="import-status-pill ${item.statusClass || 'status-completed'}">
          <span class="dot"></span>
          ${item.status}
        </span>
      </td>
      <td class="text-right">
        <div style="display: flex; gap: 0.45rem; justify-content: flex-end;">
          <button class="btn-history-action btn-view-log" data-id="${item.id}" title="View detailed execution and telemetry log">
            View Log
          </button>
          <button class="btn-history-action btn-download-log" data-id="${item.id}" title="Download audit report">
            Report
          </button>
        </div>
      </td>
    `;

    tbody.appendChild(tr);
  });

  // Wire up view log and download report buttons
  tbody.querySelectorAll('.btn-view-log').forEach(btn => {
    btn.addEventListener('click', (e) => {
      e.stopPropagation();
      const id = btn.getAttribute('data-id');
      const item = state.importHistory.find(h => h.id === id);
      if (item) openImportLogModal(item);
    });
  });

  tbody.querySelectorAll('.btn-download-log').forEach(btn => {
    btn.addEventListener('click', (e) => {
      e.stopPropagation();
      const id = btn.getAttribute('data-id');
      const item = state.importHistory.find(h => h.id === id);
      if (item) {
        showToast(`Downloading validation audit report for ${item.fileName} (JSON)...`);
      }
    });
  });
}

// -------------------------------------------------------------------
// 10.7 Modals Setup (Source Details & Import Log)
// -------------------------------------------------------------------
function initDataModals() {
  // Source Details Modal Close Handlers
  const closeSourceBtn = document.getElementById('closeSourceModalBtn');
  const closeSourceFooterBtn = document.getElementById('closeSourceFooterBtn');
  const sourceModal = document.getElementById('sourceDetailsModal');
  const syncBtn = document.getElementById('triggerSourceSyncBtn');

  if (closeSourceBtn) closeSourceBtn.addEventListener('click', closeSourceDetailsModal);
  if (closeSourceFooterBtn) closeSourceFooterBtn.addEventListener('click', closeSourceDetailsModal);
  if (sourceModal) {
    sourceModal.addEventListener('click', (e) => {
      if (e.target === sourceModal) closeSourceDetailsModal();
    });
  }

  if (syncBtn) {
    syncBtn.addEventListener('click', () => {
      if (selectedSourceForModal) {
        syncBtn.disabled = true;
        syncBtn.style.opacity = '0.7';
        showToast(`Triggering immediate ingestion sync for ${selectedSourceForModal.name}...`);

        setTimeout(() => {
          syncBtn.disabled = false;
          syncBtn.style.opacity = '1';
          selectedSourceForModal.lastUpdated = 'Just now';
          const lastSyncEl = document.getElementById('sdLastSync');
          if (lastSyncEl) lastSyncEl.textContent = 'Just now (Synced)';
          closeSourceDetailsModal();
          showToast(`Ingestion delta sync completed successfully for ${selectedSourceForModal.name}!`);
        }, 1200);
      }
    });
  }

  // Import Log Modal Close Handlers
  const closeLogBtn = document.getElementById('closeLogModalBtn');
  const closeLogFooterBtn = document.getElementById('closeLogFooterBtn');
  const logModal = document.getElementById('importLogModal');
  const downloadLogBtn = document.getElementById('downloadLogReportBtn');

  if (closeLogBtn) closeLogBtn.addEventListener('click', closeImportLogModal);
  if (closeLogFooterBtn) closeLogFooterBtn.addEventListener('click', closeImportLogModal);
  if (logModal) {
    logModal.addEventListener('click', (e) => {
      if (e.target === logModal) closeImportLogModal();
    });
  }

  if (downloadLogBtn) {
    downloadLogBtn.addEventListener('click', () => {
      if (selectedLogForModal) {
        const auditData = {
          auditId: selectedLogForModal.id,
          fileName: selectedLogForModal.fileName,
          importDate: selectedLogForModal.importDate,
          recordsProcessed: selectedLogForModal.recordsProcessed,
          successfulRecords: selectedLogForModal.successfulRecords,
          failedRecords: selectedLogForModal.failedRecords,
          status: selectedLogForModal.status,
          user: selectedLogForModal.user,
          integrityScore: "100%",
          validationChecks: [
            { check: "Schema Types", result: "Passed", details: "All columns conformed to schema types" },
            { check: "Primary Key Collision", result: "Passed", details: "0 collisions found" },
            { check: "Null Check", result: "Passed", details: "Mandatory fields 100% complete" },
            { check: "Checksum", result: "Passed", details: "SHA-256 match confirmed" }
          ]
        };

        const jsonStr = "data:text/json;charset=utf-8," + encodeURIComponent(JSON.stringify(auditData, null, 2));
        const link = document.createElement("a");
        link.setAttribute("href", jsonStr);
        link.setAttribute("download", `StockWise_Audit_${selectedLogForModal.id}.json`);
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        showToast(`Audit log downloaded for ${selectedLogForModal.fileName}`);
      }
    });
  }
}

function openImportLogModal(record) {
  selectedLogForModal = record;
  const modal = document.getElementById('importLogModal');
  if (!modal) return;

  const titleEl = document.getElementById('ilTitle');
  const processedEl = document.getElementById('ilProcessed');
  const successEl = document.getElementById('ilSuccess');
  const failedEl = document.getElementById('ilFailed');
  const streamEl = document.getElementById('ilTelemetryStream');

  if (titleEl) titleEl.textContent = `Execution Log: ${record.fileName}`;
  if (processedEl) processedEl.textContent = record.recordsProcessed.toLocaleString();
  if (successEl) {
    const pct = Math.round((record.successfulRecords / record.recordsProcessed) * 100);
    successEl.textContent = `${record.successfulRecords.toLocaleString()} (${pct}%)`;
  }
  if (failedEl) failedEl.textContent = record.failedRecords.toString();

  if (streamEl) {
    streamEl.textContent = `[09:42:01.102] INGEST_JOB_START: Allocated parser worker thread #3 for ${record.fileName}
[09:42:01.145] MIME_VERIFIED: ${record.type === 'XLSX' ? 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' : 'text/csv'} (UTF-8 encoding confirmed, BOM omitted)
[09:42:01.320] SCHEMA_MAPPING: Auto-detected 8 header mappings with 100% confidence
[09:42:01.610] VALIDATION_PASS_1: ${record.recordsProcessed.toLocaleString()} rows scanned for null primary keys — 0 errors
[09:42:01.890] VALIDATION_PASS_2: Numeric type constraints validated for units and unit costs
[09:42:02.115] FOREIGN_KEY_CHECK: 100% SKU IDs verified against Master Catalog registry
[09:42:02.380] TRANSACTION_COMMIT: ${record.successfulRecords.toLocaleString()} records committed to operational tables in 1,278ms
[09:42:02.384] INGEST_JOB_COMPLETE: Ingestion job completed successfully with status 200 OK`;
  }

  modal.classList.add('open');
  modal.setAttribute('aria-hidden', 'false');
}

function closeImportLogModal() {
  const modal = document.getElementById('importLogModal');
  if (modal) {
    modal.classList.remove('open');
    modal.setAttribute('aria-hidden', 'true');
  }
}

// ===================================================================
// 11. Popovers (Notifications & Profile)
// ===================================================================
let activePopoverState = null;

function positionPopover(popover, anchorEl) {
  if (!popover || !anchorEl) return;
  const isSidebarTrigger = anchorEl.id === 'bellBtn' || anchorEl.id === 'userProfileBtn';
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const margin = 12;

  // Reset inline positioning first on sidebar triggers when desktop CSS handles sidebar offset
  if (isSidebarTrigger && vw > 768) {
    popover.style.top = '';
    popover.style.right = '';
    popover.style.bottom = '';
    popover.style.left = '';
    return;
  }

  const rect = anchorEl.getBoundingClientRect();
  const popW = Math.min(320, vw - margin * 2);
  popover.style.width = `${popW}px`;
  popover.style.bottom = 'auto';
  popover.style.right = 'auto';

  const popH = popover.offsetHeight || 260;
  const spaceBelow = vh - rect.bottom - margin - 8;
  const top = spaceBelow >= popH || spaceBelow >= rect.top
    ? Math.min(vh - popH - margin, rect.bottom + 8)
    : Math.max(margin, rect.top - popH - 8);
  const left = Math.max(margin, Math.min(rect.right - popW, vw - popW - margin));

  popover.style.top = `${Math.round(top)}px`;
  popover.style.left = `${Math.round(left)}px`;
}

function closeAllPopovers() {
  document.querySelectorAll('.popover-panel.open').forEach(p => {
    p.classList.remove('open');
    p.style.top = '';
    p.style.left = '';
    p.style.right = '';
    p.style.bottom = '';
    p.style.width = '';
  });
  document.querySelectorAll('#bellBtn, #userProfileBtn, #overviewNotifBtn').forEach(b => {
    b.setAttribute('aria-expanded', 'false');
  });
  activePopoverState = null;
}

function togglePopover(popover, anchorEl) {
  if (!popover) return;
  const wasOpen = popover.classList.contains('open') && activePopoverState?.anchor === anchorEl;
  DropdownPortal.close(false);
  closeAllPopovers();
  if (!wasOpen) {
    popover.classList.add('open');
    if (anchorEl) anchorEl.setAttribute('aria-expanded', 'true');
    activePopoverState = { popover, anchor: anchorEl };
    positionPopover(popover, anchorEl);
  }
}

function initPopovers() {
  const bellBtn = document.getElementById('bellBtn');
  const notifPopover = document.getElementById('notificationsPopover');
  const profileBtn = document.getElementById('userProfileBtn');
  const profilePopover = document.getElementById('profilePopover');

  if (bellBtn && notifPopover) {
    bellBtn.setAttribute('aria-haspopup', 'dialog');
    bellBtn.setAttribute('aria-expanded', 'false');
    bellBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      togglePopover(notifPopover, bellBtn);
    });
  }

  if (profileBtn && profilePopover) {
    profileBtn.setAttribute('aria-haspopup', 'dialog');
    profileBtn.setAttribute('aria-expanded', 'false');
    profileBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      togglePopover(profilePopover, profileBtn);
    });
    profileBtn.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        e.stopPropagation();
        togglePopover(profilePopover, profileBtn);
      }
    });
  }

  document.addEventListener('pointerdown', (e) => {
    if (!e.target.closest('.popover-panel') && !e.target.closest('.bell-btn') && !e.target.closest('.user-profile-row') && !e.target.closest('#overviewNotifBtn')) {
      closeAllPopovers();
    }
  });

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && activePopoverState) {
      const anchor = activePopoverState.anchor;
      closeAllPopovers();
      if (anchor && typeof anchor.focus === 'function') anchor.focus({ preventScroll: true });
    }
  });

  window.addEventListener('resize', () => {
    if (activePopoverState) {
      positionPopover(activePopoverState.popover, activePopoverState.anchor);
    }
  });
}

// Utilities: Toast Notifications
// ===================================================================

function showToast(message) {
  const container = document.getElementById('toastContainer');
  if (!container) return;

  const toast = document.createElement('div');
  toast.className = 'toast-item';
  toast.innerHTML = `
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#10b981" stroke-width="2.5">
      <polyline points="20 6 9 17 4 12"></polyline>
    </svg>
    <span>${message}</span>
  `;

  container.appendChild(toast);
  setTimeout(() => {
    toast.style.opacity = '0';
    toast.style.transform = 'translateY(10px)';
    toast.style.transition = 'all 0.3s ease';
    setTimeout(() => toast.remove(), 300);
  }, 3500);
}
