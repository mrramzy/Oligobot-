/**
 * OLIGOBOT WebApp - API Client
 * Centralized API communication with error handling, retries, and caching
 */

import { getAuthHeaders, refreshAuthToken } from './auth.js';
import { sleep, retry } from './utils/helpers.js';

// ==========================================
// Configuration
// ==========================================

const API_BASE = '/api/v1';
const DEFAULT_TIMEOUT = 30000;
const MAX_RETRIES = 3;

// Cache for GET requests
const requestCache = new Map();
const CACHE_TTL = 60000; // 1 minute

// ==========================================
// Core Request Function
// ==========================================

/**
 * Make an API request with automatic retries and error handling
 * @param {string} endpoint - API endpoint (e.g., '/query')
 * @param {Object} options - Fetch options
 * @returns {Promise<Object>}
 */
async function request(endpoint, options = {}) {
  const url = `${API_BASE}${endpoint}`;
  const config = {
    headers: getAuthHeaders(),
    ...options,
    headers: {
      ...getAuthHeaders(),
      ...options.headers
    }
  };

  // Add timeout
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), options.timeout || DEFAULT_TIMEOUT);
  config.signal = controller.signal;

  try {
    const response = await fetch(url, config);
    clearTimeout(timeoutId);

    // Handle 401 - try token refresh
    if (response.status === 401) {
      const refreshed = await refreshAuthToken();
      if (refreshed) {
        // Retry with new token
        config.headers = getAuthHeaders();
        const retryResponse = await fetch(url, config);
        return handleResponse(retryResponse);
      }
      throw new ApiError('Unauthorized', 401, 'لطفاً مجدداً وارد شوید');
    }

    return handleResponse(response);
  } catch (err) {
    clearTimeout(timeoutId);

    if (err.name === 'AbortError') {
      throw new ApiError('Request timeout', 408, 'درخواست زمان‌بر بود. لطفاً مجدداً تلاش کنید');
    }
    if (err instanceof ApiError) throw err;
    throw new ApiError('Network error', 0, 'خطای شبکه. اتصال اینترنت خود را بررسی کنید');
  }
}

/**
 * Handle API response
 * @param {Response} response
 * @returns {Promise<Object>}
 */
async function handleResponse(response) {
  const contentType = response.headers.get('content-type');
  const isJson = contentType?.includes('application/json');

  let data;
  try {
    data = isJson ? await response.json() : await response.text();
  } catch {
    data = null;
  }

  if (!response.ok) {
    const message = isJson && data?.message ? data.message : `HTTP ${response.status}`;
    throw new ApiError(message, response.status, data);
  }

  return data;
}

// ==========================================
// Custom Error Class
// ==========================================

export class ApiError extends Error {
  constructor(message, status, data = null) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.data = data;
    this.isApiError = true;
  }
}

// ==========================================
// Cache Helpers
// ==========================================

function getCacheKey(endpoint, options) {
  return `${options.method || 'GET'}:${endpoint}:${JSON.stringify(options.body || {})}`;
}

function getCached(key) {
  const entry = requestCache.get(key);
  if (entry && Date.now() - entry.timestamp < CACHE_TTL) {
    return entry.data;
  }
  requestCache.delete(key);
  return null;
}

function setCache(key, data) {
  requestCache.set(key, { data, timestamp: Date.now() });
}

function clearCache(pattern) {
  if (pattern) {
    for (const key of requestCache.keys()) {
      if (key.includes(pattern)) requestCache.delete(key);
    }
  } else {
    requestCache.clear();
  }
}

// ==========================================
// API Methods
// ==========================================

export const api = {
  // --- Authentication ---
  async validateAuth(initData) {
    return request('/auth/validate', {
      method: 'POST',
      body: JSON.stringify({ init_data: initData })
    });
  },

  // --- User Profile ---
  async getProfile() {
    const key = getCacheKey('/user/profile', { method: 'GET' });
    const cached = getCached(key);
    if (cached) return cached;

    const data = await request('/user/profile');
    setCache(key, data);
    return data;
  },

  async updateProfile(updates) {
    const data = await request('/user/profile', {
      method: 'PATCH',
      body: JSON.stringify(updates)
    });
    clearCache('/user/profile');
    return data;
  },

  async setCareer(careerId) {
    return request('/user/career', {
      method: 'POST',
      body: JSON.stringify({ career: careerId })
    });
  },

  // --- Subscription ---
  async getSubscription() {
    return request('/user/subscription');
  },

  async getTiers() {
    const key = getCacheKey('/tiers', { method: 'GET' });
    const cached = getCached(key);
    if (cached) return cached;

    const data = await request('/tiers');
    setCache(key, data);
    return data;
  },

  async createPayment(tierId) {
    return request('/payment/create', {
      method: 'POST',
      body: JSON.stringify({ tier: tierId })
    });
  },

  async verifyPayment(authority) {
    return request('/payment/verify', {
      method: 'POST',
      body: JSON.stringify({ authority })
    });
  },

  async getPaymentHistory(limit = 20) {
    return request(`/payment/history?limit=${limit}`);
  },

  // --- Chat / Query ---
  async sendQuery(query, options = {}) {
    return request('/query', {
      method: 'POST',
      body: JSON.stringify({
        query,
        context: options.context || [],
        show_references: options.showReferences !== false,
        career_context: options.careerContext,
        language: options.language || 'fa',
        stream: options.stream || false
      })
    });
  },

  async sendQueryStream(query, options = {}) {
    // For streaming, we return the URL for EventSource
    const params = new URLSearchParams({
      query,
      context: JSON.stringify(options.context || []),
      show_references: String(options.showReferences !== false),
      career_context: options.careerContext || '',
      language: options.language || 'fa'
    });
    return `${API_BASE}/query/stream?${params.toString()}`;
  },

  async analyzeImage(imageFile, options = {}) {
    const formData = new FormData();
    formData.append('image', imageFile);
    if (options.expectedCategory) {
      formData.append('expected_category', options.expectedCategory);
    }

    return request('/analyze-image', {
      method: 'POST',
      headers: {
        // Don't set Content-Type for FormData
        'Authorization': getAuthHeaders().Authorization,
        'X-Telegram-Init-Data': getAuthHeaders()['X-Telegram-Init-Data']
      },
      body: formData
    });
  },

  async analyzeDocument(file, options = {}) {
    const formData = new FormData();
    formData.append('document', file);

    return request('/analyze-document', {
      method: 'POST',
      headers: {
        'Authorization': getAuthHeaders().Authorization,
        'X-Telegram-Init-Data': getAuthHeaders()['X-Telegram-Init-Data']
      },
      body: formData
    });
  },

  // --- Upload ---
  async uploadImage(file) {
    const formData = new FormData();
    formData.append('image', file);
    return request('/upload/image', {
      method: 'POST',
      headers: {
        'Authorization': getAuthHeaders().Authorization,
        'X-Telegram-Init-Data': getAuthHeaders()['X-Telegram-Init-Data']
      },
      body: formData
    });
  },

  async uploadDocument(file) {
    const formData = new FormData();
    formData.append('document', file);
    return request('/upload/document', {
      method: 'POST',
      headers: {
        'Authorization': getAuthHeaders().Authorization,
        'X-Telegram-Init-Data': getAuthHeaders()['X-Telegram-Init-Data']
      },
      body: formData
    });
  },

  // --- EADL (Expert Panel) ---
  async getPendingCases() {
    return request('/eadl/pending');
  },

  async getCase(caseId) {
    return request(`/eadl/cases/${caseId}`);
  },

  async submitReview(caseId, verdict, comment = '') {
    const data = await request(`/eadl/cases/${caseId}/review`, {
      method: 'POST',
      body: JSON.stringify({ verdict, comment })
    });
    clearCache('/eadl/pending');
    return data;
  },

  async getEADLStats() {
    return request('/eadl/stats');
  },

  async requestAccess(userInfo) {
    return request('/eadl/request-access', {
      method: 'POST',
      body: JSON.stringify(userInfo)
    });
  },

  // --- Admin ---
  async getAdminStats() {
    return request('/admin/stats');
  },

  async getAdminUsers(params = {}) {
    const query = new URLSearchParams(params).toString();
    return request(`/admin/users?${query}`);
  },

  async setUserTier(userId, tier, durationDays = 30, note = '') {
    return request('/admin/subscription/set', {
      method: 'POST',
      body: JSON.stringify({ user_id: userId, tier, duration_days: durationDays, note })
    });
  },

  async setUserOverride(userId, overrideType, expiresDays = 30, note = '', bonusQueries = 0) {
    return request('/admin/override/set', {
      method: 'POST',
      body: JSON.stringify({ user_id: userId, override_type: overrideType, expires_days: expiresDays, note, bonus_queries: bonusQueries })
    });
  },

  // --- Feedback ---
  async submitFeedback(messageId, rating, comment = '') {
    return request('/feedback', {
      method: 'POST',
      body: JSON.stringify({ message_id: messageId, rating, comment })
    });
  },

  // --- Health ---
  async healthCheck() {
    return request('/health');
  },

  // --- Cache Management ---
  clearCache(pattern) {
    clearCache(pattern);
  },

  clearAllCache() {
    clearCache();
  }
};

// ==========================================
// Utility: Retry wrapper for critical operations
// ==========================================

export async function withRetry(fn, retries = MAX_RETRIES, delay = 1000) {
  return retry(fn, retries, delay);
}

// ==========================================
// Export
// ==========================================

window.api = api;
export default api;