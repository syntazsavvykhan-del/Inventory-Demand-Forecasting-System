// StockWise Intelligence — Core Catalog and Multi-Category Demo Dataset

export const mockProducts = [
  {
    id: "prod-1",
    name: "Jaunt 360 Camera",
    sku: "SKU1337262032",
    supplier: "Jaunt",
    category: "Electronics",
    cost: 575.00,
    onHand: 13,
    onHandValue: 7475.00,
    demand: "High",
    leadTimeDays: 14,
    dailyRunRate: 7.2,
    safetyStock: 22,
    reorderPoint: 123,
    eoq: 85,
    image: "./assets/camera_360.jpg",
    urgent: true,
    estimatedDemand: "100+",
    location: "bayonne",
    forecastWape: 3.8,
    stockStatus: "Critical",
    history: [8, 6, 7, 9, 8, 10, 7, 8, 9, 11, 8, 7, 9, 10, 8, 9, 12, 10, 9, 11, 8, 9, 10, 12, 9, 8, 10, 11, 9, 10],
    forecast30: [10, 11, 9, 10, 12, 11, 10, 12, 13, 11, 10, 12, 13, 12, 11, 13, 14, 12, 13, 14, 13, 12, 14, 15, 13, 14, 15, 14, 13, 15]
  },
  {
    id: "prod-2",
    name: "Theta S Close Up 360",
    sku: "SKU2867763",
    supplier: "Theta",
    category: "Electronics",
    cost: 175.00,
    onHand: 108,
    onHandValue: 18900.00,
    demand: "Low",
    leadTimeDays: 7,
    dailyRunRate: 2.1,
    safetyStock: 15,
    reorderPoint: 30,
    eoq: 50,
    image: "./assets/theta_camera.jpg",
    urgent: false,
    estimatedDemand: "45",
    location: "bayonne",
    forecastWape: 4.1,
    stockStatus: "In Stock",
    history: [3, 2, 2, 3, 1, 2, 3, 2, 1, 2, 3, 2, 2, 3, 1, 2, 3, 2, 2, 1, 2, 3, 2, 2, 3, 1, 2, 2, 3, 2],
    forecast30: [2, 2, 3, 2, 2, 1, 2, 3, 2, 2, 2, 3, 2, 2, 1, 2, 3, 2, 2, 3, 2, 2, 1, 2, 3, 2, 2, 2, 3, 2]
  },
  {
    id: "prod-3",
    name: "SensTek Industrial Sensor Pod",
    sku: "SKU8839104",
    supplier: "SensTek",
    category: "Industrial IoT",
    cost: 320.00,
    onHand: 24,
    onHandValue: 7680.00,
    demand: "High",
    leadTimeDays: 21,
    dailyRunRate: 4.5,
    safetyStock: 30,
    reorderPoint: 125,
    eoq: 120,
    image: "./assets/iot_sensor.jpg",
    urgent: true,
    estimatedDemand: "90+",
    location: "rotterdam",
    forecastWape: 3.2,
    stockStatus: "Low Stock",
    history: [4, 5, 3, 4, 6, 5, 4, 5, 6, 4, 5, 7, 5, 4, 6, 5, 4, 6, 7, 5, 6, 4, 5, 6, 7, 5, 6, 7, 6, 7],
    forecast30: [6, 7, 6, 7, 8, 7, 6, 7, 8, 7, 6, 8, 8, 7, 7, 8, 9, 8, 7, 8, 9, 8, 7, 8, 9, 8, 8, 9, 8, 9]
  },
  {
    id: "prod-4",
    name: "Apex 4K Drone Gimbal Module",
    sku: "SKU9912041",
    supplier: "Apex Dynamics",
    category: "Electronics",
    cost: 410.00,
    onHand: 18,
    onHandValue: 7380.00,
    demand: "High",
    leadTimeDays: 12,
    dailyRunRate: 5.0,
    safetyStock: 25,
    reorderPoint: 85,
    eoq: 60,
    image: "./assets/camera_360.jpg",
    urgent: true,
    estimatedDemand: "80+",
    location: "bayonne",
    forecastWape: 4.5,
    stockStatus: "Critical",
    history: [5, 4, 6, 5, 4, 5, 6, 7, 5, 4, 6, 5, 7, 6, 5, 6, 7, 5, 6, 8, 6, 5, 7, 6, 5, 7, 6, 8, 7, 8],
    forecast30: [7, 8, 7, 8, 9, 8, 7, 8, 9, 8, 7, 9, 9, 8, 8, 9, 10, 9, 8, 9, 10, 9, 8, 9, 10, 9, 9, 10, 9, 10]
  },
  {
    id: "prod-5",
    name: "BioPure Cellular Recovery Serum",
    sku: "SKU5540192",
    supplier: "BioPure",
    category: "Health & Wellness",
    cost: 48.00,
    onHand: 340,
    onHandValue: 16320.00,
    demand: "Medium",
    leadTimeDays: 5,
    dailyRunRate: 18.0,
    safetyStock: 60,
    reorderPoint: 150,
    eoq: 200,
    image: "./assets/theta_camera.jpg",
    urgent: false,
    estimatedDemand: "120+",
    location: "dallas",
    forecastWape: 2.9,
    stockStatus: "Overstocked",
    history: [16, 18, 17, 19, 21, 20, 18, 17, 19, 22, 19, 18, 20, 21, 19, 18, 22, 21, 19, 23, 20, 19, 21, 22, 20, 19, 22, 23, 21, 22],
    forecast30: [20, 21, 20, 22, 23, 21, 20, 22, 23, 22, 21, 23, 24, 22, 23, 24, 25, 23, 24, 25, 24, 23, 25, 26, 24, 25, 26, 25, 24, 26]
  },
  {
    id: "prod-6",
    name: "Lumina Adaptive Smart Mesh Lamp",
    sku: "SKU6629104",
    supplier: "Apex Dynamics",
    category: "Smart Home",
    cost: 89.00,
    onHand: 62,
    onHandValue: 5518.00,
    demand: "Medium",
    leadTimeDays: 10,
    dailyRunRate: 4.8,
    safetyStock: 20,
    reorderPoint: 68,
    eoq: 75,
    image: "./assets/iot_sensor.jpg",
    urgent: false,
    estimatedDemand: "65",
    location: "bayonne",
    forecastWape: 3.9,
    stockStatus: "In Stock",
    history: [4, 5, 4, 6, 5, 4, 5, 6, 5, 4, 5, 7, 5, 4, 6, 5, 4, 6, 7, 5, 6, 4, 5, 6, 7, 5, 6, 7, 6, 7],
    forecast30: [5, 5, 6, 5, 6, 5, 5, 6, 7, 6, 5, 6, 7, 6, 5, 7, 7, 6, 7, 8, 7, 6, 7, 8, 7, 7, 8, 7, 6, 8]
  },
  {
    id: "prod-7",
    name: "AeroShield Thermal Tech Parka",
    sku: "SKU7710394",
    supplier: "Jaunt",
    category: "Apparel",
    cost: 145.00,
    onHand: 42,
    onHandValue: 6090.00,
    demand: "High",
    leadTimeDays: 18,
    dailyRunRate: 6.0,
    safetyStock: 35,
    reorderPoint: 143,
    eoq: 90,
    image: "./assets/camera_360.jpg",
    urgent: true,
    estimatedDemand: "85+",
    location: "rotterdam",
    forecastWape: 4.7,
    stockStatus: "Low Stock",
    history: [6, 7, 5, 6, 8, 7, 6, 7, 8, 6, 7, 9, 7, 6, 8, 7, 6, 8, 9, 7, 8, 6, 7, 8, 9, 7, 8, 9, 8, 9],
    forecast30: [8, 9, 8, 9, 10, 9, 8, 9, 10, 9, 8, 10, 11, 9, 10, 11, 12, 10, 11, 12, 11, 10, 12, 13, 11, 12, 13, 12, 11, 13]
  },
  {
    id: "prod-8",
    name: "Theta Precision Gimbal Rig",
    sku: "SKU8192305",
    supplier: "Theta",
    category: "Electronics",
    cost: 230.00,
    onHand: 85,
    onHandValue: 19550.00,
    demand: "Low",
    leadTimeDays: 8,
    dailyRunRate: 3.0,
    safetyStock: 18,
    reorderPoint: 42,
    eoq: 45,
    image: "./assets/theta_camera.jpg",
    urgent: false,
    estimatedDemand: "30",
    location: "dallas",
    forecastWape: 3.5,
    stockStatus: "In Stock",
    history: [3, 4, 3, 3, 2, 4, 3, 3, 4, 2, 3, 4, 3, 3, 4, 3, 2, 4, 3, 3, 4, 2, 3, 4, 3, 3, 4, 3, 2, 4],
    forecast30: [3, 3, 4, 3, 3, 2, 3, 4, 3, 3, 3, 4, 3, 3, 2, 3, 4, 3, 3, 4, 3, 3, 2, 3, 4, 3, 3, 3, 4, 3]
  },
  {
    id: "prod-9",
    name: "SensTek Edge Node Gateway",
    sku: "SKU9930219",
    supplier: "SensTek",
    category: "Industrial IoT",
    cost: 490.00,
    onHand: 16,
    onHandValue: 7840.00,
    demand: "High",
    leadTimeDays: 25,
    dailyRunRate: 3.2,
    safetyStock: 28,
    reorderPoint: 108,
    eoq: 70,
    image: "./assets/iot_sensor.jpg",
    urgent: true,
    estimatedDemand: "75+",
    location: "bayonne",
    forecastWape: 3.4,
    stockStatus: "Critical",
    history: [3, 4, 3, 4, 5, 4, 3, 4, 5, 3, 4, 6, 4, 3, 5, 4, 3, 5, 6, 4, 5, 3, 4, 5, 6, 4, 5, 6, 5, 6],
    forecast30: [5, 5, 4, 5, 6, 5, 4, 5, 6, 5, 4, 6, 7, 5, 6, 7, 8, 6, 7, 8, 7, 6, 8, 9, 7, 8, 9, 8, 7, 9]
  },
  {
    id: "prod-10",
    name: "Aura Hydro-Shield Electrolytes",
    sku: "SKU3381902",
    supplier: "BioPure",
    category: "Health & Wellness",
    cost: 22.50,
    onHand: 540,
    onHandValue: 12150.00,
    demand: "Medium",
    leadTimeDays: 4,
    dailyRunRate: 35.0,
    safetyStock: 90,
    reorderPoint: 230,
    eoq: 350,
    image: "./assets/theta_camera.jpg",
    urgent: false,
    estimatedDemand: "250+",
    location: "bayonne",
    forecastWape: 2.5,
    stockStatus: "Overstocked",
    history: [32, 35, 34, 38, 41, 39, 36, 34, 38, 42, 38, 36, 39, 41, 38, 36, 43, 41, 38, 45, 40, 38, 41, 43, 40, 38, 44, 45, 42, 44],
    forecast30: [40, 42, 40, 44, 46, 42, 40, 44, 46, 44, 42, 46, 48, 44, 46, 48, 50, 46, 48, 50, 48, 46, 50, 52, 48, 50, 52, 50, 48, 52]
  },
  {
    id: "prod-11",
    name: "OmniSense Spectral Thermal Imager",
    sku: "SKU7729104",
    supplier: "SensTek",
    category: "Industrial IoT",
    cost: 890.00,
    onHand: 0,
    onHandValue: 0.00,
    demand: "High",
    leadTimeDays: 30,
    dailyRunRate: 2.5,
    safetyStock: 15,
    reorderPoint: 40,
    eoq: 45,
    image: "./assets/iot_sensor.jpg",
    urgent: true,
    estimatedDemand: "50+",
    location: "bayonne",
    forecastWape: 4.2,
    stockStatus: "Out of Stock",
    history: [3, 2, 4, 3, 2, 4, 3, 2, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    forecast30: [3, 4, 3, 4, 5, 4, 3, 5, 4, 5, 6, 5, 4, 5, 6, 5, 6, 7, 5, 6, 7, 6, 7, 8, 6, 7, 8, 7, 8, 9]
  },
  {
    id: "prod-12",
    name: "Vanguard Titan Ergonomic Rig",
    sku: "SKU9102488",
    supplier: "Apex Dynamics",
    category: "Electronics",
    cost: 380.00,
    onHand: 74,
    onHandValue: 28120.00,
    demand: "Medium",
    leadTimeDays: 14,
    dailyRunRate: 3.8,
    safetyStock: 25,
    reorderPoint: 55,
    eoq: 60,
    image: "./assets/camera_360.jpg",
    urgent: false,
    estimatedDemand: "55",
    location: "rotterdam",
    forecastWape: 3.1,
    stockStatus: "In Stock",
    history: [4, 5, 3, 4, 5, 4, 3, 5, 4, 3, 4, 5, 4, 3, 5, 4, 3, 5, 4, 3, 4, 5, 4, 3, 5, 4, 3, 4, 5, 4],
    forecast30: [4, 4, 5, 4, 4, 5, 4, 5, 4, 5, 5, 4, 5, 5, 4, 5, 6, 5, 5, 6, 5, 5, 6, 6, 5, 6, 6, 5, 6, 6]
  }
];

export const reorderShowcaseItems = [
  {
    id: "prod-1",
    name: "Jaunt 360 Camera",
    demandBadge: "High demand",
    estimatedDemand: "100+",
    inStock: 13,
    image: "./assets/camera_360.jpg",
    cost: 575.00,
    suggestedReorder: 85,
    sku: "SKU1337262032",
    supplier: "Jaunt Optics"
  },
  {
    id: "prod-3",
    name: "SensTek Industrial Sensor Pod",
    demandBadge: "Critical stockout",
    estimatedDemand: "90+",
    inStock: 24,
    image: "./assets/iot_sensor.jpg",
    cost: 320.00,
    suggestedReorder: 120,
    sku: "SKU8839104",
    supplier: "SensTek Germany"
  },
  {
    id: "prod-4",
    name: "Apex 4K Drone Gimbal Module",
    demandBadge: "High demand",
    estimatedDemand: "80+",
    inStock: 18,
    image: "./assets/camera_360.jpg",
    cost: 410.00,
    suggestedReorder: 60,
    sku: "SKU9912041",
    supplier: "Apex Dynamics"
  }
];

// Overview Dashboard Analytics Data (Illustrative Demo Datasets)
export const overviewSalesTrends = {
  '7d': {
    labels: ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'],
    unitsSold: [64, 72, 85, 91, 78, 105, 98],
    movingAvg: [68, 70, 74, 79, 81, 84, 86],
    totalUnits: '593 units',
    growth: '+11.8%'
  },
  '30d': {
    labels: ['Oct 05', 'Oct 10', 'Oct 15', 'Oct 20', 'Oct 25', 'Oct 30', 'Nov 04'],
    unitsSold: [52, 68, 74, 62, 88, 94, 102],
    movingAvg: [55, 60, 66, 71, 78, 83, 89],
    totalUnits: '2,840 units',
    growth: '+14.2%'
  },
  '90d': {
    labels: ['Aug W1', 'Aug W3', 'Sep W1', 'Sep W3', 'Oct W1', 'Oct W3', 'Nov W1'],
    unitsSold: [180, 210, 245, 230, 290, 315, 340],
    movingAvg: [190, 205, 225, 245, 270, 295, 315],
    totalUnits: '9,450 units',
    growth: '+22.5%'
  },
  'ytd': {
    labels: ['Q1 Jan', 'Q1 Mar', 'Q2 May', 'Q2 Jun', 'Q3 Aug', 'Q3 Sep', 'Q4 Nov'],
    unitsSold: [620, 740, 890, 950, 1120, 1280, 1390],
    movingAvg: [650, 710, 810, 900, 1010, 1140, 1250],
    totalUnits: '34,200 units',
    growth: '+31.4%'
  }
};

export const catalogBreakdownData = {
  byCategory: [
    { label: 'Electronics', count: 596, value: '$524,400', pct: 42, color: '#7c3aed' },
    { label: 'Industrial IoT', count: 398, value: '$349,600', pct: 28, color: '#f43f5e' },
    { label: 'Health & Wellness', count: 256, value: '$224,750', pct: 18, color: '#8b5cf6' },
    { label: 'Smart Home', count: 114, value: '$99,900', pct: 8, color: '#38bdf8' },
    { label: 'Apparel', count: 56, value: '$50,000', pct: 4, color: '#ec4899' }
  ],
  byHealth: [
    { label: 'Optimal Stock', count: 1051, value: '$924,000', pct: 74, color: '#10b981' },
    { label: 'Low Stock (< 7d)', count: 227, value: '$199,780', pct: 16, color: '#f59e0b' },
    { label: 'Reorder Point Breached', count: 99, value: '$87,400', pct: 7, color: '#f43f5e' },
    { label: 'Critical / Stockout', count: 43, value: '$37,470', pct: 3, color: '#dc2626' }
  ]
};

export const recentInventoryActivity = [
  {
    id: 'act-1',
    product: 'Jaunt 360 Camera',
    sku: 'SKU1337262032',
    type: 'Fulfillment Outflow',
    qty: -14,
    date: 'Today, 11:20 AM',
    badgeType: 'outflow'
  },
  {
    id: 'act-2',
    product: 'SensTek Industrial Sensor Pod',
    sku: 'SKU8839104',
    type: 'PO-9382 Received',
    qty: +120,
    date: 'Today, 09:45 AM',
    badgeType: 'inflow'
  },
  {
    id: 'act-3',
    product: 'Theta S Close Up 360',
    sku: 'SKU2867763',
    type: 'Customer Order Dispatched',
    qty: -8,
    date: 'Today, 08:15 AM',
    badgeType: 'outflow'
  },
  {
    id: 'act-4',
    product: 'Apex 4K Drone Gimbal Module',
    sku: 'SKU9912041',
    type: 'Regional DC Transfer',
    qty: -12,
    date: 'Yesterday, 04:30 PM',
    badgeType: 'transfer'
  },
  {
    id: 'act-5',
    product: 'Aura Hydro-Shield Electrolytes',
    sku: 'SKU3381902',
    type: 'Batch PO-9310 Received',
    qty: +250,
    date: 'Yesterday, 01:10 PM',
    badgeType: 'inflow'
  },
  {
    id: 'act-6',
    product: 'AeroShield Thermal Tech Parka',
    sku: 'SKU7710394',
    type: 'Cycle Count Audit Adjustment',
    qty: +3,
    date: 'Nov 02, 03:00 PM',
    badgeType: 'audit'
  }
];

export const lowStockAlerts = [
  {
    id: 'alert-1',
    prodId: 'prod-1',
    product: 'Jaunt 360 Camera',
    sku: 'SKU1337262032',
    available: 13,
    rop: 123,
    priority: 'Critical',
    daysLeft: '1.8 days',
    image: './assets/camera_360.jpg',
    supplier: 'Jaunt'
  },
  {
    id: 'alert-2',
    prodId: 'prod-4',
    product: 'Apex 4K Drone Gimbal Module',
    sku: 'SKU9912041',
    available: 18,
    rop: 85,
    priority: 'Critical',
    daysLeft: '3.6 days',
    image: './assets/camera_360.jpg',
    supplier: 'Apex Dynamics'
  },
  {
    id: 'alert-3',
    prodId: 'prod-9',
    product: 'SensTek Edge Node Gateway',
    sku: 'SKU9930219',
    available: 16,
    rop: 108,
    priority: 'Urgent',
    daysLeft: '5.0 days',
    image: './assets/iot_sensor.jpg',
    supplier: 'SensTek'
  },
  {
    id: 'alert-4',
    prodId: 'prod-3',
    product: 'SensTek Industrial Sensor Pod',
    sku: 'SKU8839104',
    available: 24,
    rop: 125,
    priority: 'Urgent',
    daysLeft: '5.3 days',
    image: './assets/iot_sensor.jpg',
    supplier: 'SensTek'
  }
];

export const forecastingModelBenchmarks = [
  {
    id: 'xgboost',
    name: 'XGBoost (Tweedie)',
    tag: 'Recommended ★',
    wape: '45.95%',
    mae: '4.91 units',
    rmse: '6.75 units',
    latency: 'Not measured',
    status: 'Best validation WAPE',
    confidenceBand: '95% CI'
  },
  {
    id: 'random_forest',
    name: 'Random Forest',
    tag: 'Tree Ensemble',
    wape: '46.33%',
    mae: '4.95 units',
    rmse: '6.82 units',
    latency: 'Not measured',
    status: 'Available',
    confidenceBand: '95% CI'
  },
  {
    id: 'lightgbm',
    name: 'LightGBM (Tweedie)',
    tag: 'API Default',
    wape: '46.55%',
    mae: '4.97 units',
    rmse: '6.93 units',
    latency: 'Not measured',
    status: 'Available',
    confidenceBand: '95% CI'
  },
  {
    id: 'linear_regression',
    name: 'Linear Regression',
    tag: 'Regression Baseline',
    wape: '47.00%',
    mae: '5.02 units',
    rmse: '7.04 units',
    latency: 'Not measured',
    status: 'Available',
    confidenceBand: '95% CI'
  },
  {
    id: 'moving_average_7d',
    name: 'Moving Average (7d)',
    tag: 'Statistical Benchmark',
    wape: '50.16%',
    mae: '5.36 units',
    rmse: '7.57 units',
    latency: 'Not measured',
    status: 'Benchmark only',
    confidenceBand: '—'
  }
];

// ===================================================================
// Data Management Page Datasets
// ===================================================================

export const mockDataSources = [
  {
    id: 'sales-history',
    name: 'Historical Sales Data',
    description: 'Daily transaction records, actual orders fulfilled, promotion lifts, and sales velocity.',
    status: 'Connected',
    statusClass: 'status-connected',
    recordsCount: '124,500 rows',
    lastUpdated: 'Today at 09:40 AM',
    format: 'CSV / Automated Snowflake Feed',
    syncFreq: 'Daily at 04:00 UTC',
    fieldsCount: 14,
    health: '100% Validated'
  },
  {
    id: 'product-catalog',
    name: 'Product Catalog Master',
    description: 'Master SKU codes, product hierarchies, category classifications, unit costs, and specs.',
    status: 'Connected',
    statusClass: 'status-connected',
    recordsCount: '1,280 SKUs',
    lastUpdated: 'Nov 03, 2026, 18:15 PM',
    format: 'REST API / SAP Master Data',
    syncFreq: 'Hourly Sync',
    fieldsCount: 22,
    health: '100% Validated'
  },
  {
    id: 'current-inventory',
    name: 'Current Inventory Balances',
    description: 'Real-time on-hand stock quantities, storage allocations, safety stock targets, and ROP limits.',
    status: 'Active Sync',
    statusClass: 'status-syncing',
    recordsCount: '8 Distribution Hubs',
    lastUpdated: '12 mins ago',
    format: 'WMS Webhook Telemetry',
    syncFreq: 'Real-time (15 min interval)',
    fieldsCount: 16,
    health: '99.8% Healthy'
  },
  {
    id: 'supplier-leadtime',
    name: 'Supplier & Lead-Time Data',
    description: 'Approved vendor registry, minimum order quantities (MOQs), delivery transit variances, and SLA terms.',
    status: 'Verified',
    statusClass: 'status-connected',
    recordsCount: '6 Global Vendors',
    lastUpdated: 'Nov 01, 2026, 11:30 AM',
    format: 'Vendor EDI Portal',
    syncFreq: 'Weekly Refresh',
    fieldsCount: 12,
    health: '98.5% SLA Match'
  }
];

export const mockValidationDiagnostics = [
  {
    id: 'missing-values',
    category: 'Missing Values',
    rule: 'Check required columns for null or empty values',
    status: 'Passed',
    badgeClass: 'passed',
    count: '0 Nulls Detected',
    detail: 'All mandatory attributes (Date, SKU, Product Name, Current Stock) are 100% complete.'
  },
  {
    id: 'duplicate-records',
    category: 'Duplicate Records',
    rule: 'Composite primary key validation (SKU ID + Date)',
    status: 'Passed',
    badgeClass: 'passed',
    count: '0 Collisions',
    detail: 'Zero duplicate entries across 124,500 historical rows. Primary keys strictly unique.'
  },
  {
    id: 'invalid-data-types',
    category: 'Invalid Data Types',
    rule: 'Numeric parsing and type casting constraints',
    status: 'Passed',
    badgeClass: 'passed',
    count: '0 Type Errors',
    detail: 'Units, costs, and lead times conform to numeric float/integer schemas.'
  },
  {
    id: 'missing-sku-ids',
    category: 'Missing SKU IDs',
    rule: 'Foreign key integrity check against Master Catalog',
    status: 'Passed',
    badgeClass: 'passed',
    count: '0 Orphan Rows',
    detail: '100% of imported SKUs map directly to approved products in the Master Catalog.'
  },
  {
    id: 'invalid-dates',
    category: 'Invalid Dates',
    rule: 'ISO-8601 calendar syntax and sequence continuity',
    status: 'Passed',
    badgeClass: 'passed',
    count: '0 Malformed',
    detail: 'Timestamps strictly conform to YYYY-MM-DD. No future dates or leap-year distortions.'
  },
  {
    id: 'negative-quantities',
    category: 'Negative Quantities',
    rule: 'Non-negative balance & order volume constraint',
    status: 'Warning Resolved',
    badgeClass: 'warning',
    count: '1 Resolved',
    detail: 'Found 1 negative stock return record in Bayonne DC; auto-imputed as customer return credit.'
  }
];

export const mockImportHistory = [
  {
    id: 'imp-1092',
    fileName: 'q4_inventory_master_2026.csv',
    type: 'CSV',
    importDate: 'Nov 04, 2026, 09:42 AM',
    recordsProcessed: 24500,
    successfulRecords: 24500,
    failedRecords: 0,
    status: 'Completed',
    statusClass: 'status-completed',
    user: 'Kunal Agarwal',
    size: '4.8 MB'
  },
  {
    id: 'imp-1091',
    fileName: 'historical_sales_october_v3.xlsx',
    type: 'XLSX',
    importDate: 'Nov 02, 2026, 14:15 PM',
    recordsProcessed: 98200,
    successfulRecords: 98188,
    failedRecords: 12,
    status: 'Completed with Warnings',
    statusClass: 'status-warning',
    user: 'Supply Operations',
    size: '18.4 MB'
  },
  {
    id: 'imp-1090',
    fileName: 'supplier_sla_leadtimes_q4.csv',
    type: 'CSV',
    importDate: 'Oct 28, 2026, 11:20 AM',
    recordsProcessed: 1280,
    successfulRecords: 1280,
    failedRecords: 0,
    status: 'Completed',
    statusClass: 'status-completed',
    user: 'Procurement Desk',
    size: '340 KB'
  },
  {
    id: 'imp-1089',
    fileName: 'rotterdam_dc_audit_snapshot.xlsx',
    type: 'XLSX',
    importDate: 'Oct 24, 2026, 16:45 PM',
    recordsProcessed: 14800,
    successfulRecords: 14795,
    failedRecords: 5,
    status: 'Completed with Warnings',
    statusClass: 'status-warning',
    user: 'Logistics Lead',
    size: '3.1 MB'
  },
  {
    id: 'imp-1088',
    fileName: 'legacy_pos_batch_september.csv',
    type: 'CSV',
    importDate: 'Oct 15, 2026, 08:10 AM',
    recordsProcessed: 84000,
    successfulRecords: 84000,
    failedRecords: 0,
    status: 'Completed',
    statusClass: 'status-completed',
    user: 'Data Engineering',
    size: '14.2 MB'
  }
];

export const mockMappingFields = [
  { field: 'Date', key: 'date', required: true, desc: 'Transaction or snapshot date (YYYY-MM-DD)', defaultCol: 'transaction_date' },
  { field: 'SKU ID', key: 'sku', required: true, desc: 'Unique catalog product identifier (e.g. SKU-1001)', defaultCol: 'sku_id' },
  { field: 'Units Sold', key: 'units_sold', required: true, desc: 'Historical daily sales or order volume', defaultCol: 'units_sold' },
  { field: 'Product Name', key: 'name', required: false, desc: 'Commercial product title (metadata reference)', defaultCol: 'product_name' },
  { field: 'Current Stock', key: 'on_hand', required: false, desc: 'Updates on-hand catalog inventory balance if present', defaultCol: 'current_stock' },
  { field: 'Unit Cost', key: 'cost', required: false, desc: 'Unit selling/cost price ($)', defaultCol: 'unit_cost' },
  { field: 'Supplier ID', key: 'supplier', required: false, desc: 'Vendor identifier or manufacturer name', defaultCol: 'supplier' },
  { field: 'Lead Time', key: 'lead_time', required: false, desc: 'Supplier delivery transit lead time (days)', defaultCol: 'lead_time_days' }
];

