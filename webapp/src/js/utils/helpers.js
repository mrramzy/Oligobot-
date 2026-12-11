/**
 * OLIGOBOT WebApp - Utility Helpers
 * Common utility functions used across the application
 */

// ==========================================
// DOM Utilities
// ==========================================

/**
 * Create element with attributes and children
 * @param {string} tag - HTML tag name
 * @param {Object} attrs - Attributes object
 * @param {...(string|Node)} children - Child nodes or text
 * @returns {HTMLElement}
 */
export function createElement(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  Object.entries(attrs).forEach(([key, value]) => {
    if (key === 'class') {
      el.className = value;
    } else if (key === 'style' && typeof value === 'object') {
      Object.assign(el.style, value);
    } else if (key.startsWith('on') && typeof value === 'function') {
      el.addEventListener(key.slice(2).toLowerCase(), value);
    } else if (key === 'dataset' && typeof value === 'object') {
      Object.entries(value).forEach(([k, v]) => el.dataset[k] = v);
    } else {
      el.setAttribute(key, value);
    }
  });
  children.forEach(child => {
    if (child instanceof Node) {
      el.appendChild(child);
    } else if (child != null) {
      el.appendChild(document.createTextNode(String(child)));
    }
  });
  return el;
}

/**
 * Query selector with optional context
 * @param {string} selector
 * @param {Element} [context=document]
 * @returns {Element|null}
 */
export function $(selector, context = document) {
  return context.querySelector(selector);
}

/**
 * Query selector all with optional context
 * @param {string} selector
 * @param {Element} [context=document]
 * @returns {NodeList}
 */
export function $$(selector, context = document) {
  return context.querySelectorAll(selector);
}

/**
 * Add event listener with automatic cleanup
 * @param {Element} el
 * @param {string} event
 * @param {Function} handler
 * @param {Object} [options]
 * @returns {Function} Cleanup function
 */
export function on(el, event, handler, options) {
  el.addEventListener(event, handler, options);
  return () => el.removeEventListener(event, handler, options);
}

/**
 * Delegate event to parent
 * @param {Element} parent
 * @param {string} selector
 * @param {string} event
 * @param {Function} handler
 * @returns {Function} Cleanup function
 */
export function delegate(parent, selector, event, handler) {
  const fn = (e) => {
    const target = e.target.closest(selector);
    if (target && parent.contains(target)) {
      handler.call(target, e);
    }
  };
  parent.addEventListener(event, fn);
  return () => parent.removeEventListener(event, fn);
}

// ==========================================
// String Utilities
// ==========================================

/**
 * Escape HTML special characters
 * @param {string} str
 * @returns {string}
 */
export function escapeHtml(str) {
  const div = document.createElement('div');
  div.textContent = str;
  return div.innerHTML;
}

/**
 * Truncate string with ellipsis
 * @param {string} str
 * @param {number} length
 * @returns {string}
 */
export function truncate(str, length = 100) {
  if (str.length <= length) return str;
  return str.slice(0, length).trim() + '…';
}

/**
 * Generate unique ID
 * @param {string} [prefix='']
 * @returns {string}
 */
export function uid(prefix = '') {
  return prefix + Math.random().toString(36).slice(2, 10) + Date.now().toString(36);
}

/**
 * Slugify string for URLs
 * @param {string} str
 * @returns {string}
 */
export function slugify(str) {
  return str
    .toLowerCase()
    .trim()
    .replace(/[^\w\s-]/g, '')
    .replace(/[\s_-]+/g, '-')
    .replace(/^-+|-+$/g, '');
}

/**
 * Capitalize first letter
 * @param {string} str
 * @returns {string}
 */
export function capitalize(str) {
  return str.charAt(0).toUpperCase() + str.slice(1);
}

/**
 * Convert to title case
 * @param {string} str
 * @returns {string}
 */
export function titleCase(str) {
  return str.replace(/\w\S*/g, (txt) => txt.charAt(0).toUpperCase() + txt.substr(1).toLowerCase());
}

// ==========================================
// Number & Date Utilities
// ==========================================

/**
 * Format number with Persian/Arabic digits
 * @param {number} num
 * @param {Object} [options]
 * @returns {string}
 */
export function formatNumber(num, options = {}) {
  const { locale = 'fa-IR', notation = 'standard', maximumFractionDigits = 0 } = options;
  return new Intl.NumberFormat(locale, { notation, maximumFractionDigits }).format(num);
}

/**
 * Format bytes to human readable
 * @param {number} bytes
 * @param {number} [decimals=1]
 * @returns {string}
 */
export function formatBytes(bytes, decimals = 1) {
  if (bytes === 0) return '0 بایت';
  const k = 1024;
  const sizes = ['بایت', 'کیلوبایت', 'مگابایت', 'گیگابایت', 'ترابایت'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return parseFloat((bytes / Math.pow(k, i)).toFixed(decimals)) + ' ' + sizes[i];
}

/**
 * Format duration in milliseconds to human readable
 * @param {number} ms
 * @returns {string}
 */
export function formatDuration(ms) {
  if (ms < 1000) return `${ms}ms`;
  if (ms < 60000) return `${(ms / 1000).toFixed(1)}s`;
  if (ms < 3600000) return `${Math.floor(ms / 60000)}د ${Math.floor((ms % 60000) / 1000)}ث`;
  return `${Math.floor(ms / 3600000)}س ${Math.floor((ms % 3600000) / 60000)}د`;
}

/**
 * Debounce function
 * @param {Function} fn
 * @param {number} delay
 * @returns {Function}
 */
export function debounce(fn, delay) {
  let timeoutId;
  return (...args) => {
    clearTimeout(timeoutId);
    timeoutId = setTimeout(() => fn(...args), delay);
  };
}

/**
 * Throttle function
 * @param {Function} fn
 * @param {number} limit
 * @returns {Function}
 */
export function throttle(fn, limit) {
  let inThrottle;
  return (...args) => {
    if (!inThrottle) {
      fn(...args);
      inThrottle = true;
      setTimeout(() => inThrottle = false, limit);
    }
  };
}

/**
 * Deep clone object
 * @param {*} obj
 * @returns {*}
 */
export function deepClone(obj) {
  if (obj === null || typeof obj !== 'object') return obj;
  if (obj instanceof Date) return new Date(obj);
  if (obj instanceof Array) return obj.map(item => deepClone(item));
  if (obj instanceof Object) {
    const clone = {};
    for (const key in obj) {
      if (obj.hasOwnProperty(key)) {
        clone[key] = deepClone(obj[key]);
      }
    }
    return clone;
  }
}

/**
 * Merge objects deeply
 * @param {Object} target
 * @param {...Object} sources
 * @returns {Object}
 */
export function deepMerge(target, ...sources) {
  if (!sources.length) return target;
  const source = sources.shift();
  if (isObject(target) && isObject(source)) {
    for (const key in source) {
      if (isObject(source[key])) {
        if (!target[key]) Object.assign(target, { [key]: {} });
        deepMerge(target[key], source[key]);
      } else {
        Object.assign(target, { [key]: source[key] });
      }
    }
  }
  return deepMerge(target, ...sources);
}

function isObject(item) {
  return item && typeof item === 'object' && !Array.isArray(item);
}

// ==========================================
// Storage Utilities
// ==========================================

/**
 * Safe localStorage getter
 * @param {string} key
 * @param {*} defaultValue
 * @returns {*}
 */
export function getStorage(key, defaultValue = null) {
  try {
    const item = localStorage.getItem(key);
    return item ? JSON.parse(item) : defaultValue;
  } catch {
    return defaultValue;
  }
}

/**
 * Safe localStorage setter
 * @param {string} key
 * @param {*} value
 * @returns {boolean}
 */
export function setStorage(key, value) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
    return true;
  } catch {
    return false;
  }
}

/**
 * Remove from localStorage
 * @param {string} key
 */
export function removeStorage(key) {
  try {
    localStorage.removeItem(key);
  } catch {}
}

// ==========================================
// URL & Query Utilities
// ==========================================

/**
 * Parse query string to object
 * @param {string} [query=window.location.search]
 * @returns {Object}
 */
export function parseQuery(query = window.location.search) {
  return Object.fromEntries(new URLSearchParams(query.slice(1)));
}

/**
 * Build query string from object
 * @param {Object} params
 * @returns {string}
 */
export function buildQuery(params) {
  return new URLSearchParams(params).toString();
}

/**
 * Get absolute URL from relative
 * @param {string} path
 * @returns {string}
 */
export function absoluteUrl(path) {
  return new URL(path, window.location.origin).href;
}

// ==========================================
// Color Utilities
// ==========================================

/**
 * Convert hex to rgba
 * @param {string} hex
 * @param {number} alpha
 * @returns {string}
 */
export function hexToRgba(hex, alpha = 1) {
  const result = /^#?([a-f\d]{2})([a-f\d]{2})([a-f\d]{2})$/i.exec(hex);
  if (!result) return hex;
  const r = parseInt(result[1], 16);
  const g = parseInt(result[2], 16);
  const b = parseInt(result[3], 16);
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

/**
 * Lighten or darken color
 * @param {string} hex
 * @param {number} amount - -1 to 1
 * @returns {string}
 */
export function adjustColor(hex, amount) {
  const result = /^#?([a-f\d]{2})([a-f\d]{2})([a-f\d]{2})$/i.exec(hex);
  if (!result) return hex;
  let r = parseInt(result[1], 16);
  let g = parseInt(result[2], 16);
  let b = parseInt(result[3], 16);
  r = Math.max(0, Math.min(255, r + Math.round(amount * 255)));
  g = Math.max(0, Math.min(255, g + Math.round(amount * 255)));
  b = Math.max(0, Math.min(255, b + Math.round(amount * 255)));
  return '#' + [r, g, b].map(x => x.toString(16).padStart(2, '0')).join('');
}

// ==========================================
// Array Utilities
// ==========================================

/**
 * Chunk array into smaller arrays
 * @param {Array} arr
 * @param {number} size
 * @returns {Array[]}
 */
export function chunk(arr, size) {
  const result = [];
  for (let i = 0; i < arr.length; i += size) {
    result.push(arr.slice(i, i + size));
  }
  return result;
}

/**
 * Unique array by key
 * @param {Array} arr
 * @param {string|Function} key
 * @returns {Array}
 */
export function uniqueBy(arr, key) {
  const seen = new Set();
  return arr.filter(item => {
    const k = typeof key === 'function' ? key(item) : item[key];
    if (seen.has(k)) return false;
    seen.add(k);
    return true;
  });
}

/**
 * Group array by key
 * @param {Array} arr
 * @param {string|Function} key
 * @returns {Object}
 */
export function groupBy(arr, key) {
  return arr.reduce((acc, item) => {
    const k = typeof key === 'function' ? key(item) : item[key];
    (acc[k] = acc[k] || []).push(item);
    return acc;
  }, {});
}

/**
 * Shuffle array (Fisher-Yates)
 * @param {Array} arr
 * @returns {Array}
 */
export function shuffle(arr) {
  const result = [...arr];
  for (let i = result.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [result[i], result[j]] = [result[j], result[i]];
  }
  return result;
}

// ==========================================
// Promise Utilities
// ==========================================

/**
 * Sleep for ms
 * @param {number} ms
 * @returns {Promise<void>}
 */
export function sleep(ms) {
  return new Promise(resolve => setTimeout(resolve, ms));
}

/**
 * Retry promise with exponential backoff
 * @param {Function} fn
 * @param {number} retries
 * @param {number} baseDelay
 * @returns {Promise<*>}
 */
export async function retry(fn, retries = 3, baseDelay = 1000) {
  try {
    return await fn();
  } catch (err) {
    if (retries <= 0) throw err;
    await sleep(baseDelay);
    return retry(fn, retries - 1, baseDelay * 2);
  }
}

/**
 * Promise with timeout
 * @param {Promise} promise
 * @param {number} ms
 * @param {string} [message='Timeout']
 * @returns {Promise<*>}
 */
export function withTimeout(promise, ms, message = 'Timeout') {
  return Promise.race([
    promise,
    new Promise((_, reject) => setTimeout(() => reject(new Error(message)), ms))
  ]);
}

/**
 * Run promises in parallel with concurrency limit
 * @param {Function[]} tasks
 * @param {number} limit
 * @returns {Promise<Array>}
 */
export async function parallelLimit(tasks, limit) {
  const results = [];
  const executing = [];
  for (const task of tasks) {
    const promise = Promise.resolve().then(() => task());
    results.push(promise);
    if (limit <= tasks.length) {
      const e = promise.then(() => executing.splice(executing.indexOf(e), 1));
      executing.push(e);
      if (executing.length >= limit) {
        await Promise.race(executing);
      }
    }
  }
  return Promise.all(results);
}

// ==========================================
// Validation Utilities
// ==========================================

/**
 * Validate email
 * @param {string} email
 * @returns {boolean}
 */
export function isValidEmail(email) {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);
}

/**
 * Validate Iranian mobile number
 * @param {string} phone
 * @returns {boolean}
 */
export function isValidIranMobile(phone) {
  return /^(\+98|0)?9\d{9}$/.test(phone.replace(/\s/g, ''));
}

/**
 * Validate Iranian national code
 * @param {string} code
 * @returns {boolean}
 */
export function isValidNationalCode(code) {
  if (!/^\d{10}$/.test(code)) return false;
  const check = parseInt(code[9], 10);
  const sum = code.slice(0, 9).reduce((acc, digit, i) => acc + parseInt(digit, 10) * (10 - i), 0);
  const remainder = sum % 11;
  return (remainder < 2 && check === remainder) || (remainder >= 2 && check === 11 - remainder);
}

/**
 * Sanitize filename
 * @param {string} filename
 * @returns {string}
 */
export function sanitizeFilename(filename) {
  return filename
    .replace(/[<>:"/\\|?*\x00-\x1F]/g, '_')
    .replace(/^\.+/, '')
    .substring(0, 255);
}

// ==========================================
// Device & Browser Detection
// ==========================================

/**
 * Check if running in Telegram WebApp
 * @returns {boolean}
 */
export function isTelegramWebApp() {
  return window.Telegram && window.Telegram.WebApp;
}

/**
 * Check if PWA is installed
 * @returns {boolean}
 */
export function isPWAInstalled() {
  return window.matchMedia('(display-mode: standalone)').matches ||
         window.navigator.standalone === true;
}

/**
 * Check if online
 * @returns {boolean}
 */
export function isOnline() {
  return navigator.onLine;
}

/**
 * Get device type
 * @returns {'mobile'|'tablet'|'desktop'}
 */
export function getDeviceType() {
  const width = window.innerWidth;
  if (width < 640) return 'mobile';
  if (width < 1024) return 'tablet';
  return 'desktop';
}

/**
 * Check if iOS
 * @returns {boolean}
 */
export function isIOS() {
  return /iPad|iPhone|iPod/.test(navigator.userAgent) && !window.MSStream;
}

/**
 * Check if Android
 * @returns {boolean}
 */
export function isAndroid() {
  return /Android/.test(navigator.userAgent);
}

// ==========================================
// Clipboard Utilities
// ==========================================

/**
 * Copy text to clipboard
 * @param {string} text
 * @returns {Promise<boolean>}
 */
export async function copyToClipboard(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    // Fallback for older browsers
    const textarea = document.createElement('textarea');
    textarea.value = text;
    textarea.style.position = 'fixed';
    textarea.style.opacity = '0';
    document.body.appendChild(textarea);
    textarea.select();
    try {
      document.execCommand('copy');
      document.body.removeChild(textarea);
      return true;
    } catch {
      document.body.removeChild(textarea);
      return false;
    }
  }
}

// ==========================================
// File Utilities
// ==========================================

/**
 * Read file as base64
 * @param {File} file
 * @returns {Promise<string>}
 */
export function readFileAsBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result.split(',')[1]);
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });
}

/**
 * Read file as text
 * @param {File} file
 * @returns {Promise<string>}
 */
export function readFileAsText(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = reject;
    reader.readAsText(file);
  });
}

/**
 * Create file download
 * @param {Blob|string} content
 * @param {string} filename
 * @param {string} [mimeType]
 */
export function downloadFile(content, filename, mimeType = 'text/plain') {
  const blob = content instanceof Blob ? content : new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

// ==========================================
// Export all utilities
// ==========================================
export const utils = {
  createElement, $, $$, on, delegate,
  escapeHtml, truncate, uid, slugify, capitalize, titleCase,
  formatNumber, formatBytes, formatDuration,
  debounce, throttle, deepClone, deepMerge,
  getStorage, setStorage, removeStorage,
  parseQuery, buildQuery, absoluteUrl,
  hexToRgba, adjustColor,
  chunk, uniqueBy, groupBy, shuffle,
  sleep, retry, withTimeout, parallelLimit,
  isValidEmail, isValidIranMobile, isValidNationalCode, sanitizeFilename,
  isTelegramWebApp, isPWAInstalled, isOnline, getDeviceType, isIOS, isAndroid,
  copyToClipboard, readFileAsBase64, readFileAsText, downloadFile
};

window.utils = utils;
window.formatBytes = formatBytes;
window.copyToClipboard = copyToClipboard;
export default utils;