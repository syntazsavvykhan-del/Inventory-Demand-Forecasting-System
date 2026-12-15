// ===================================================================
// StockWise Intelligence — Backend API Client & DTO Mappers
// ===================================================================

function resolveApiBase() {
  const envUrl =
    typeof import.meta !== 'undefined' && import.meta.env && import.meta.env.VITE_API_BASE_URL
      ? String(import.meta.env.VITE_API_BASE_URL).trim()
      : '';

  if (envUrl) {
    const clean = envUrl.replace(/\/+$/, '');
    return clean.endsWith('/api') ? clean : `${clean}/api`;
  }

  if (typeof window !== 'undefined' && window.__STOCKWISE_API_BASE__) {
    const winClean = String(window.__STOCKWISE_API_BASE__).trim().replace(/\/+$/, '');
    return winClean.endsWith('/api') ? winClean : `${winClean}/api`;
  }

  return '/api';
}

const API_BASE = resolveApiBase();

async function requestJson(path, options = {}) {
  const url = `${API_BASE}${path}`;
  const isFormData = typeof FormData !== 'undefined' && options.body instanceof FormData;
  const headers = isFormData
    ? { ...(options.headers || {}) }
    : { 'Content-Type': 'application/json', ...(options.headers || {}) };

  const response = await fetch(url, { ...options, headers });
  if (!response.ok) {
    let detail = `${response.status} ${response.statusText}`;
    try {
      const payload = await response.json();
      if (payload?.detail) {
        detail = typeof payload.detail === 'string' ? payload.detail : JSON.stringify(payload.detail);
      }
    } catch {
      // ignore non-JSON error body
    }
    throw new Error(detail);
  }
  return response.json();
}

export function deriveStockStatus(onHand, safetyStock, reorderPoint, reorderStatus) {
  if (onHand <= 0) return 'Out of Stock';
  if (reorderStatus === 'CRITICAL' || onHand <= safetyStock) return 'Critical';
  if (reorderStatus === 'REORDER_NOW' || reorderStatus === 'LOW_STOCK' || onHand <= reorderPoint) {
    return 'Low Stock';
  }
  if (onHand > Math.max(300, reorderPoint * 3)) return 'Overstocked';
  return 'In Stock';
}

export function deriveDemandTier(dailyRate) {
  if (dailyRate >= 8) return 'High';
  if (dailyRate >= 3) return 'Medium';
  return 'Low';
}

export function mapBackendPriorityToUi(reorderStatus, onHand, safetyStock, reorderPoint, dailyRate) {
  if (reorderStatus === 'CRITICAL') return { priority: 'Critical', badgeClass: 'critical' };
  if (reorderStatus === 'REORDER_NOW') return { priority: 'High', badgeClass: 'high' };
  if (reorderStatus === 'LOW_STOCK') return { priority: 'Medium', badgeClass: 'medium' };
  if (reorderStatus === 'HEALTHY') return { priority: 'Low', badgeClass: 'low' };

  const runway = dailyRate > 0 ? onHand / dailyRate : 99;
  if (onHand <= safetyStock || runway < 3.0) return { priority: 'Critical', badgeClass: 'critical' };
  if (onHand <= reorderPoint || runway <= 7.0) return { priority: 'High', badgeClass: 'high' };
  if (runway <= 14.0) return { priority: 'Medium', badgeClass: 'medium' };
  return { priority: 'Low', badgeClass: 'low' };
}

export function mapCatalogAndReorderToProduct(catalogItem, reorderItem = null, existingProduct = null) {
  const cost = Number(catalogItem.unit_price ?? existingProduct?.cost ?? 0);
  const onHand = Number(catalogItem.current_stock ?? existingProduct?.onHand ?? 0);
  const dailyRunRate = Number(
    reorderItem?.avg_daily_demand ?? catalogItem.avg_daily_sales_30d ?? existingProduct?.dailyRunRate ?? 0
  );
  const safetyStock = Math.round(
    reorderItem?.safety_stock ?? existingProduct?.safetyStock ?? Math.max(4, dailyRunRate * 2.5)
  );
  const reorderPoint = Math.round(
    reorderItem?.reorder_point ?? catalogItem.suggested_reorder_point ?? existingProduct?.reorderPoint ?? 20
  );
  const minOrderQty = Number(catalogItem.min_order_qty ?? existingProduct?.minOrderQty ?? 10);
  const suggestedQty = Number(reorderItem?.suggested_order_qty ?? 0);
  const eoq = suggestedQty > 0 ? suggestedQty : minOrderQty;
  const reorderStatus = reorderItem?.reorder_status || existingProduct?.reorderStatus || null;
  const stockStatus = deriveStockStatus(onHand, safetyStock, reorderPoint, reorderStatus);
  const demand = deriveDemandTier(dailyRunRate);
  const runway =
    reorderItem?.days_of_stock_remaining ??
    (dailyRunRate > 0 ? Number((onHand / dailyRunRate).toFixed(1)) : 99);

  return {
    id: catalogItem.sku_id,
    sku: catalogItem.sku_id,
    name: catalogItem.name,
    category: catalogItem.category || 'General',
    supplier: catalogItem.supplier || existingProduct?.supplier || 'StockWise Vendor',
    location: (catalogItem.location || existingProduct?.location || 'bayonne').toLowerCase(),
    image: catalogItem.image || existingProduct?.image || './assets/camera_360.jpg',
    cost,
    onHand,
    onHandValue: Number((onHand * cost).toFixed(2)),
    demand,
    leadTimeDays: Number(catalogItem.lead_time_days ?? 7),
    dailyRunRate: Number(dailyRunRate.toFixed(2)),
    safetyStock,
    reorderPoint,
    targetStock: Math.round(reorderItem?.target_stock ?? reorderPoint + dailyRunRate * 30),
    eoq,
    minOrderQty,
    urgent: stockStatus === 'Critical' || stockStatus === 'Out of Stock',
    estimatedDemand: `${Math.round(dailyRunRate * 14)}+`,
    forecastWape: existingProduct?.forecastWape ?? 45.95,
    stockStatus,
    reorderStatus,
    daysOfStockRemaining: runway,
    actionRecommendation: reorderItem?.action_recommendation || '',
    estimatedOrderCost: Number(reorderItem?.estimated_order_cost ?? eoq * cost),
    history: existingProduct?.history || [],
    forecast30: existingProduct?.forecast30 || []
  };
}

export async function checkBackendHealth() {
  return requestJson('/health');
}

export async function fetchCatalog({ category, search } = {}) {
  const params = new URLSearchParams();
  if (category && category !== 'all') params.set('category', category);
  if (search) params.set('search', search);
  const qs = params.toString();
  return requestJson(`/catalog${qs ? `?${qs}` : ''}`);
}

export async function createCatalogSku(payload) {
  return requestJson('/catalog', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function patchCatalogSku(skuId, payload) {
  return requestJson(`/catalog/${encodeURIComponent(skuId)}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
}

export async function fetchForecast(skuId, { horizonDays = 30, model = 'xgboost' } = {}) {
  const params = new URLSearchParams({
    horizon_days: String(horizonDays),
    model: String(model),
  });
  return requestJson(`/forecast/${encodeURIComponent(skuId)}?${params.toString()}`);
}

export async function fetchSalesHistory(skuId, days = 90) {
  return requestJson(`/sales-history/${encodeURIComponent(skuId)}?days=${encodeURIComponent(days)}`);
}

export async function fetchBenchmarks() {
  return requestJson('/benchmarks');
}

export async function fetchReorders({ serviceLevel = 0.95, statusFilter } = {}) {
  const params = new URLSearchParams({ service_level: String(serviceLevel) });
  if (statusFilter) params.set('status_filter', statusFilter);
  return requestJson(`/reorder?${params.toString()}`);
}

export async function placePurchaseOrder({ skuId, orderQuantity, serviceLevel = 0.95, notes = '' }) {
  return requestJson('/reorder', {
    method: 'POST',
    body: JSON.stringify({
      sku_id: skuId,
      order_quantity: orderQuantity,
      service_level: serviceLevel,
      notes,
    }),
  });
}

export async function fetchPurchaseOrders({ skuId, limit = 50 } = {}) {
  const params = new URLSearchParams({ limit: String(limit) });
  if (skuId) params.set('sku_id', skuId);
  return requestJson(`/orders?${params.toString()}`);
}

export async function fetchBacktest(skuId, { serviceLevel = 0.95, leadTimeDays, moq, includeDailySeries = false } = {}) {
  const params = new URLSearchParams({
    sku_id: skuId,
    service_level: String(serviceLevel),
    include_daily_series: String(includeDailySeries),
  });
  if (leadTimeDays != null) params.set('lead_time_days', String(leadTimeDays));
  if (moq != null) params.set('moq', String(moq));
  return requestJson(`/backtest?${params.toString()}`);
}

export async function fetchOverview({ days = 30, location = 'all' } = {}) {
  const params = new URLSearchParams({ days: String(days) });
  if (location && location !== 'all') params.set('location', location);
  return requestJson(`/overview?${params.toString()}`);
}

export async function fetchImports(limit = 50) {
  return requestJson(`/imports?limit=${encodeURIComponent(limit)}`);
}

export async function uploadDataset(file, columnMapping = null) {
  const formData = new FormData();
  formData.append('file', file);
  if (columnMapping) {
    formData.append('column_mapping', JSON.stringify(columnMapping));
  }
  return requestJson('/upload', {
    method: 'POST',
    body: formData,
  });
}

export async function retrainModels() {
  return requestJson('/retrain', { method: 'POST' });
}
