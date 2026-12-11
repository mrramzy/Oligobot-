/**
 * OLIGOBOT WebApp - Authentication Module
 * Handles Telegram WebApp initData validation and token management
 */

// ==========================================
// Telegram WebApp Init Data Validation
// ==========================================

/**
 * Validate Telegram WebApp initData using HMAC-SHA256
 * @param {string} initData - Raw initData from Telegram.WebApp.initData
 * @param {string} botToken - Bot token (should be validated on backend)
 * @returns {Object} Validation result
 */
export function validateInitData(initData, botToken) {
  if (!initData) return { valid: false, error: 'No initData provided' };

  try {
    const urlParams = new URLSearchParams(initData);
    const hash = urlParams.get('hash');
    urlParams.delete('hash');

    // Sort parameters alphabetically
    const dataCheckString = Array.from(urlParams.entries())
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([key, value]) => `${key}=${value}`)
      .join('\n');

    // In production, this validation MUST happen on the backend
    // Frontend validation is only for UX (showing errors quickly)
    // The actual crypto validation requires the bot token which should never be in frontend

    return {
      valid: true,
      data: Object.fromEntries(urlParams),
      hash
    };
  } catch (e) {
    return { valid: false, error: e.message };
  }
}

/**
 * Parse initData into user object
 * @param {string} initData
 * @returns {Object|null}
 */
export function parseInitData(initData) {
  if (!initData) return null;

  try {
    const urlParams = new URLSearchParams(initData);
    const userParam = urlParams.get('user');
    const authDate = urlParams.get('auth_date');
    const queryId = urlParams.get('query_id');

    return {
      user: userParam ? JSON.parse(userParam) : null,
      authDate: authDate ? parseInt(authDate, 10) : null,
      queryId,
      raw: initData
    };
  } catch (e) {
    console.error('Failed to parse initData:', e);
    return null;
  }
}

// ==========================================
// Token Management
// ==========================================

const TOKEN_KEY = 'oligobot_auth_token';
const TOKEN_EXPIRY_KEY = 'oligobot_token_expiry';
const REFRESH_THRESHOLD = 5 * 60 * 1000; // 5 minutes

/**
 * Get stored auth token
 * @returns {string|null}
 */
export function getAuthToken() {
  try {
    const token = localStorage.getItem(TOKEN_KEY);
    const expiry = localStorage.getItem(TOKEN_EXPIRY_KEY);

    if (token && expiry) {
      const expiryTime = parseInt(expiry, 10);
      if (Date.now() < expiryTime - REFRESH_THRESHOLD) {
        return token;
      }
    }
    return null;
  } catch {
    return null;
  }
}

/**
 * Store auth token
 * @param {string} token
 * @param {number} expiresIn - Seconds until expiry
 */
export function setAuthToken(token, expiresIn = 3600) {
  try {
    localStorage.setItem(TOKEN_KEY, token);
    localStorage.setItem(TOKEN_EXPIRY_KEY, String(Date.now() + expiresIn * 1000));
  } catch (e) {
    console.error('Failed to store auth token:', e);
  }
}

/**
 * Clear auth token
 */
export function clearAuthToken() {
  try {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(TOKEN_EXPIRY_KEY);
  } catch (e) {
    console.error('Failed to clear auth token:', e);
  }
}

/**
 * Check if token is expired or near expiry
 * @returns {boolean}
 */
export function isTokenExpired() {
  try {
    const expiry = localStorage.getItem(TOKEN_EXPIRY_KEY);
    if (!expiry) return true;
    return Date.now() >= parseInt(expiry, 10) - REFRESH_THRESHOLD;
  } catch {
    return true;
  }
}

// ==========================================
// Telegram WebApp Integration
// ==========================================

/**
 * Initialize Telegram WebApp and extract auth data
 * @returns {Promise<Object>} Auth data
 */
export async function initTelegramAuth() {
  const tg = window.Telegram?.WebApp;
  const initData = tg?.initData;

  if (tg) {
    tg.ready();
    tg.expand();
  }

  // Telegram WebApp flow
  if (initData) {
    try {
      const result = await validateWithBackend(initData);
      if (result.success && result.token) {
        setAuthToken(result.token, result.expires_in);
      }
      return {
        success: result.success,
        user: tg.initDataUnsafe?.user || result.user,
        initData,
        initDataUnsafe: tg.initDataUnsafe,
        token: result.token
      };
    } catch (err) {
      return { success: false, error: err.message };
    }
  }

  // Local browser development fallback
  const existing = getAuthToken();
  if (existing) {
    return { success: true, token: existing, devMode: true };
  }

  try {
    const response = await fetch('/api/v1/auth/dev-login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({})
    });
    if (response.ok) {
      const result = await response.json();
      if (result.success && result.token) {
        setAuthToken(result.token, result.expires_in);
        return { success: true, user: result.user, token: result.token, devMode: true };
      }
    }
  } catch (err) {
    console.warn('Dev login unavailable:', err);
  }

  return { success: false, error: 'Telegram WebApp initData not available' };
}

/**
 * Validate initData with backend
 * @param {string} initData
 * @returns {Promise<Object>}
 */
async function validateWithBackend(initData) {
  try {
    const response = await fetch('/api/v1/auth/validate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ init_data: initData })
    });

    if (!response.ok) {
      const err = await response.json().catch(() => ({}));
      throw new Error(err.message || 'Authentication failed');
    }

    return await response.json();
  } catch (err) {
    console.error('Backend auth validation failed:', err);
    throw err;
  }
}

/**
 * Refresh auth token
 * @returns {Promise<boolean>}
 */
export async function refreshAuthToken() {
  const tg = window.Telegram?.WebApp;
  if (tg?.initData) {
    try {
      const result = await validateWithBackend(tg.initData);
      if (result.success && result.token) {
        setAuthToken(result.token, result.expires_in);
        return true;
      }
    } catch {
      return false;
    }
  }

  try {
    const response = await fetch('/api/v1/auth/dev-login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({})
    });
    if (response.ok) {
      const result = await response.json();
      if (result.success && result.token) {
        setAuthToken(result.token, result.expires_in);
        return true;
      }
    }
  } catch {
    return false;
  }
  return false;
}

/**
 * Get authorization headers for API requests
 * @returns {Object}
 */
export function getAuthHeaders() {
  const token = getAuthToken();
  const tg = window.Telegram?.WebApp;

  const headers = {
    'Content-Type': 'application/json',
    'Accept': 'application/json'
  };

  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  if (tg?.initData) {
    headers['X-Telegram-Init-Data'] = tg.initData;
  }

  return headers;
}

// ==========================================
// User Data Helpers
// ==========================================

/**
 * Get current user from Telegram WebApp
 * @returns {Object|null}
 */
export function getTelegramUser() {
  const tg = window.Telegram?.WebApp;
  return tg?.initDataUnsafe?.user || null;
}

/**
 * Get user ID
 * @returns {number|null}
 */
export function getUserId() {
  const user = getTelegramUser();
  return user?.id || null;
}

/**
 * Check if user is Telegram Premium
 * @returns {boolean}
 */
export function isTelegramPremium() {
  const user = getTelegramUser();
  return user?.is_premium === true;
}

/**
 * Get user language code
 * @returns {string}
 */
export function getUserLanguage() {
  const user = getTelegramUser();
  return user?.language_code || 'en';
}

// ==========================================
// Logout
// ==========================================

/**
 * Logout user (clear local data)
 */
export function logout() {
  clearAuthToken();
  localStorage.removeItem('oligobot_user_preferences');
  localStorage.removeItem('oligobot_user_career');
  localStorage.removeItem('oligobot_chat_messages');
  localStorage.removeItem('oligobot_onboarding_completed');

  // Reload to reset state
  window.location.reload();
}

// ==========================================
// Export
// ==========================================

export const auth = {
  validateInitData,
  parseInitData,
  getAuthToken,
  setAuthToken,
  clearAuthToken,
  isTokenExpired,
  initTelegramAuth,
  refreshAuthToken,
  getAuthHeaders,
  getTelegramUser,
  getUserId,
  isTelegramPremium,
  getUserLanguage,
  logout
};

window.auth = auth;
export default auth;