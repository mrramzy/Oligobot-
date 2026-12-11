/**
 * OLIGOBOT WebApp - Date & Time Utilities
 * Persian (Jalali) and Gregorian date handling with moment-jalaali
 */

// ==========================================
// Persian Month Names
// ==========================================
const PERSIAN_MONTHS = [
  'فروردین', 'اردیبهشت', 'خرداد', 'تیر', 'مرداد', 'شهریور',
  'مهر', 'آبان', 'آذر', 'دی', 'بهمن', 'اسفند'
];

const PERSIAN_MONTHS_SHORT = [
  'فرو', 'ارد', 'خرد', 'تیر', 'مرد', 'شهر',
  'مهر', 'آبا', 'آذر', 'دی', 'بهم', 'اسف'
];

const PERSIAN_WEEKDAYS = [
  'یکشنبه', 'دوشنبه', 'سه‌شنبه', 'چهارشنبه', 'پنج‌شنبه', 'جمعه', 'شنبه'
];

const PERSIAN_WEEKDAYS_SHORT = ['۱ش', '۲ش', '۳ش', '۴ش', '۵ش', 'جم', 'ش'];

// ==========================================
// Persian Digits
// ==========================================
const PERSIAN_DIGITS = ['۰', '۱', '۲', '۳', '۴', '۵', '۶', '۷', '۸', '۹'];

function toPersianDigits(str) {
  return String(str).replace(/\d/g, d => PERSIAN_DIGITS[parseInt(d, 10)]);
}

function toEnglishDigits(str) {
  return String(str).replace(/[۰-۹]/g, d => PERSIAN_DIGITS.indexOf(d));
}

// ==========================================
// Moment.js Wrapper (if available)
// ==========================================
let momentLib = null;

function getMoment() {
  if (momentLib) return momentLib;
  if (window.moment) {
    momentLib = window.moment;
    // Load jalali plugin if available
    if (window.moment && window.moment.loadPersian) {
      window.moment.loadPersian({ dialect: 'persian-modern', usePersianDigits: true });
    }
    return momentLib;
  }
  return null;
}

// ==========================================
// Date Formatting Functions
// ==========================================

/**
 * Format date to Persian (Jalali) string
 * @param {Date|string|number} date
 * @param {string} [format='jYYYY/jMM/jDD']
 * @returns {string}
 */
export function formatJalali(date, format = 'jYYYY/jMM/jDD') {
  const m = getMoment();
  if (!m) {
    // Fallback without moment
    return formatJalaliFallback(date, format);
  }
  return m(date).locale('fa').format(format);
}

/**
 * Format date to Persian with time
 * @param {Date|string|number} date
 * @param {boolean} [includeSeconds=false]
 * @returns {string}
 */
export function formatJalaliDateTime(date, includeSeconds = false) {
  const format = includeSeconds ? 'jYYYY/jMM/jDD HH:mm:ss' : 'jYYYY/jMM/jDD HH:mm';
  return formatJalali(date, format);
}

/**
 * Format relative time in Persian (e.g., "۲ ساعت پیش")
 * @param {Date|string|number} date
 * @returns {string}
 */
export function formatRelativeJalali(date) {
  const m = getMoment();
  if (!m) {
    return formatRelativeFallback(date);
  }
  return m(date).locale('fa').fromNow();
}

/**
 * Format Gregorian date
 * @param {Date|string|number} date
 * @param {string} [format='YYYY/MM/DD']
 * @returns {string}
 */
export function formatGregorian(date, format = 'YYYY/MM/DD') {
  const m = getMoment();
  if (!m) {
    const d = new Date(date);
    return d.toISOString().split('T')[0].replace(/-/g, '/');
  }
  return m(date).format(format);
}

/**
 * Format time only
 * @param {Date|string|number} date
 * @param {boolean} [includeSeconds=false]
 * @returns {string}
 */
export function formatTime(date, includeSeconds = false) {
  const m = getMoment();
  if (!m) {
    const d = new Date(date);
    const h = d.getHours().toString().padStart(2, '0');
    const min = d.getMinutes().toString().padStart(2, '0');
    if (includeSeconds) {
      const s = d.getSeconds().toString().padStart(2, '0');
      return `${h}:${min}:${s}`;
    }
    return `${h}:${min}`;
  }
  return m(date).format(includeSeconds ? 'HH:mm:ss' : 'HH:mm');
}

/**
 * Get Persian weekday name
 * @param {Date|string|number} date
 * @param {boolean} [short=false]
 * @returns {string}
 */
export function getPersianWeekday(date, short = false) {
  const m = getMoment();
  if (!m) {
    const d = new Date(date);
    const day = d.getDay(); // 0 = Sunday
    return short ? PERSIAN_WEEKDAYS_SHORT[day] : PERSIAN_WEEKDAYS[day];
  }
  return m(date).locale('fa').format(short ? 'ddd' : 'dddd');
}

/**
 * Get Persian month name
 * @param {Date|string|number} date
 * @param {boolean} [short=false]
 * @returns {string}
 */
export function getPersianMonth(date, short = false) {
  const m = getMoment();
  if (!m) {
    const d = new Date(date);
    // This is approximate without moment-jalaali
    return short ? 'ماه' : 'ماه';
  }
  return m(date).locale('fa').format(short ? 'jMMM' : 'jMMMM');
}

/**
 * Get today's date in Persian
 * @returns {string}
 */
export function getTodayJalali() {
  return formatJalali(new Date());
}

/**
 * Get current time in Persian
 * @returns {string}
 */
export function getCurrentTime() {
  return formatTime(new Date());
}

// ==========================================
// Fallback Functions (without moment.js)
// ==========================================

// Simple Gregorian to Jalali conversion (approximate)
function gregorianToJalali(gy, gm, gd) {
  const g_d_m = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334];
  let jy;
  if (gy > 1600) {
    jy = 979;
    gy -= 1600;
  } else {
    jy = 0;
    gy -= 621;
  }
  const gy2 = (gm > 2) ? (gy + 1) : gy;
  let days = (365 * gy) + Math.floor((gy2 + 3) / 4) - Math.floor((gy2 + 99) / 100) + Math.floor((gy2 + 399) / 400) - 80 + gd + g_d_m[gm - 1];
  jy += 33 * Math.floor(days / 12053);
  days %= 12053;
  jy += 4 * Math.floor(days / 1461);
  days %= 1461;
  if (days > 365) {
    jy += Math.floor((days - 1) / 365);
    days = (days - 1) % 365;
  }
  const jm = (days < 186) ? 1 + Math.floor(days / 31) : 7 + Math.floor((days - 186) / 30);
  const jd = 1 + ((days < 186) ? (days % 31) : ((days - 186) % 30));
  return [jy, jm, jd];
}

function formatJalaliFallback(date, format) {
  const d = new Date(date);
  const [jy, jm, jd] = gregorianToJalali(d.getFullYear(), d.getMonth() + 1, d.getDate());
  const h = d.getHours().toString().padStart(2, '0');
  const min = d.getMinutes().toString().padStart(2, '0');
  const s = d.getSeconds().toString().padStart(2, '0');

  return format
    .replace('jYYYY', toPersianDigits(jy))
    .replace('jYY', toPersianDigits(jy % 100).padStart(2, '۰'))
    .replace('jMMMM', PERSIAN_MONTHS[jm - 1])
    .replace('jMMM', PERSIAN_MONTHS_SHORT[jm - 1])
    .replace('jMM', toPersianDigits(jm).padStart(2, '۰'))
    .replace('jM', toPersianDigits(jm))
    .replace('jDD', toPersianDigits(jd).padStart(2, '۰'))
    .replace('jD', toPersianDigits(jd))
    .replace('HH', h)
    .replace('mm', min)
    .replace('ss', s);
}

function formatRelativeFallback(date) {
  const now = new Date();
  const then = new Date(date);
  const diffMs = now - then;
  const diffSec = Math.floor(diffMs / 1000);
  const diffMin = Math.floor(diffSec / 60);
  const diffHour = Math.floor(diffMin / 60);
  const diffDay = Math.floor(diffHour / 24);

  if (diffSec < 60) return 'لحظاتی پیش';
  if (diffMin < 60) return `${toPersianDigits(diffMin)} دقیقه پیش`;
  if (diffHour < 24) return `${toPersianDigits(diffHour)} ساعت پیش`;
  if (diffDay < 7) return `${toPersianDigits(diffDay)} روز پیش`;
  return formatJalaliFallback(then, 'jYYYY/jMM/jDD');
}

// ==========================================
// Date Parsing
// ==========================================

/**
 * Parse Persian date string to Date object
 * @param {string} str - e.g., "1403/07/15"
 * @returns {Date|null}
 */
export function parseJalali(str) {
  const m = getMoment();
  if (!m) return null;
  const parsed = m(str, 'jYYYY/jMM/jDD', 'fa', true);
  return parsed.isValid() ? parsed.toDate() : null;
}

/**
 * Parse datetime string
 * @param {string} str
 * @returns {Date|null}
 */
export function parseDateTime(str) {
  const m = getMoment();
  if (!m) return new Date(str);
  const parsed = m(str, 'jYYYY/jMM/jDD HH:mm', 'fa', true);
  return parsed.isValid() ? parsed.toDate() : null;
}

// ==========================================
// Date Calculations
// ==========================================

/**
 * Add days to date
 * @param {Date} date
 * @param {number} days
 * @returns {Date}
 */
export function addDays(date, days) {
  const result = new Date(date);
  result.setDate(result.getDate() + days);
  return result;
}

/**
 * Add months to date
 * @param {Date} date
 * @param {number} months
 * @returns {Date}
 */
export function addMonths(date, months) {
  const result = new Date(date);
  result.setMonth(result.getMonth() + months);
  return result;
}

/**
 * Get start of day
 * @param {Date} date
 * @returns {Date}
 */
export function startOfDay(date) {
  const result = new Date(date);
  result.setHours(0, 0, 0, 0);
  return result;
}

/**
 * Get end of day
 * @param {Date} date
 * @returns {Date}
 */
export function endOfDay(date) {
  const result = new Date(date);
  result.setHours(23, 59, 59, 999);
  return result;
}

/**
 * Check if date is today
 * @param {Date} date
 * @returns {boolean}
 */
export function isToday(date) {
  const today = new Date();
  return date.toDateString() === today.toDateString();
}

/**
 * Check if date is yesterday
 * @param {Date} date
 * @returns {boolean}
 */
export function isYesterday(date) {
  const yesterday = new Date();
  yesterday.setDate(yesterday.getDate() - 1);
  return date.toDateString() === yesterday.toDateString();
}

/**
 * Get difference in days
 * @param {Date} date1
 * @param {Date} date2
 * @returns {number}
 */
export function diffDays(date1, date2) {
  const oneDay = 24 * 60 * 60 * 1000;
  return Math.round(Math.abs(date1 - date2) / oneDay);
}

// ==========================================
// Export all
// ==========================================
export const dateUtils = {
  formatJalali,
  formatJalaliDateTime,
  formatRelativeJalali,
  formatGregorian,
  formatTime,
  getPersianWeekday,
  getPersianMonth,
  getTodayJalali,
  getCurrentTime,
  parseJalali,
  parseDateTime,
  addDays,
  addMonths,
  startOfDay,
  endOfDay,
  isToday,
  isYesterday,
  diffDays,
  toPersianDigits,
  toEnglishDigits
};

window.dateUtils = dateUtils;
window.formatRelativeJalali = formatRelativeJalali;
window.formatJalali = formatJalali;
window.formatTime = formatTime;
export default dateUtils;