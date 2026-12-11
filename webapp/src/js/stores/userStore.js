/**
 * OLIGOBOT WebApp - User Store
 * Manages user profile, subscription, career, preferences
 */

// ==========================================
// Subscription Tiers
// ==========================================

const SUBSCRIPTION_TIERS = {
  free: {
    id: 'free',
    label: 'رایگان',
    labelEn: 'Free',
    dailyQueries: 10,
    monthlyPrice: 0,
    features: ['text_queries', 'basic_rag'],
    color: '#64748b'
  },
  basic: {
    id: 'basic',
    label: 'پایه',
    labelEn: 'Basic',
    dailyQueries: 50,
    monthlyPrice: 150000,
    features: ['text_queries', 'image_analysis', 'document_analysis', 'full_rag', 'references'],
    color: '#0ea5e9'
  },
  pro: {
    id: 'pro',
    label: 'حرفه‌ای',
    labelEn: 'Pro',
    dailyQueries: 200,
    monthlyPrice: 350000,
    features: ['text_queries', 'image_analysis', 'document_analysis', 'full_rag', 'references', 'priority_support', 'expert_panel'],
    color: '#6366f1'
  },
  enterprise: {
    id: 'enterprise',
    label: 'سازمانی',
    labelEn: 'Enterprise',
    dailyQueries: -1, // Unlimited
    monthlyPrice: 800000,
    features: ['text_queries', 'image_analysis', 'document_analysis', 'full_rag', 'references', 'priority_support', 'expert_panel', 'api_access', 'custom_kb'],
    color: '#f59e0b'
  }
};

// ==========================================
// Career Options
// ==========================================

const CAREER_OPTIONS = [
  { id: 'mls', label: 'متخصص علوم آزمایشگاهی (MLS)', icon: '🧪', description: 'تکنسین و متخصص آزمایشگاه' },
  { id: 'pathologist', label: 'پاتولوژیست', icon: '🔬', description: 'پزشک متخصص پاتولوژی' },
  { id: 'hematologist', label: 'هماتولوژیست', icon: '🩸', description: 'پزشک متخصص هماتولوژی' },
  { id: 'resident', label: 'دانشجوی تخصص/استاد', icon: '🎓', description: 'دانشجوی پزشکی یا تخصص' },
  { id: 'student', label: 'دانشجوی علوم آزمایشگاهی', icon: '📚', description: 'دانشجوی مقطع کارشناسی/ارشد' },
  { id: 'technician', label: 'تکنسین آزمایشگاه', icon: '🔧', description: 'تکنسین و کارشناس آزمایشگاه' },
  { id: 'researcher', label: 'پژوهشگر', icon: '📊', description: 'پژوهشگر علوم پزشکی/زیست' },
  { id: 'other', label: 'سایر', icon: '👤', description: 'سایر مشاغل مرتبط' }
];

// ==========================================
// User Store (Alpine.js store)
// ==========================================

document.addEventListener('alpine:init', () => {
  Alpine.store('userStore', {
    // State
    user: null,
    profile: null,
    subscription: null,
    career: null,
    isAdmin: false,
    isExpert: false,
    paymentHistory: [],
    preferences: {
      language: 'fa',
      theme: 'system',
      showReferences: true,
      compactMode: false,
      notifications: true,
      autoScroll: true
    },
    isLoading: false,
    error: null,

    // Telegram WebApp init data
    initData: null,
    initDataUnsafe: null,

    // Computed
    get isAuthenticated() {
      return !!this.user;
    },

    get displayName() {
      return this.profile?.display_name || this.user?.first_name || 'کاربر';
    },

    get tier() {
      return this.subscription?.tier || 'free';
    },

    get tierConfig() {
      return SUBSCRIPTION_TIERS[this.tier] || SUBSCRIPTION_TIERS.free;
    },

    get remainingQueries() {
      return this.subscription?.remaining_queries ?? this.tierConfig.dailyQueries;
    },

    get isUnlimited() {
      return this.tierConfig.dailyQueries === -1;
    },

    get canQuery() {
      return this.isUnlimited || this.remainingQueries > 0;
    },

    get careerConfig() {
      return CAREER_OPTIONS.find(c => c.id === this.career) || CAREER_OPTIONS[0];
    },

    // Actions
    async init() {
      this.loadFromStorage();
      await this.initTelegramWebApp();
    },

    _authHeaders() {
      if (window.auth?.getAuthHeaders) {
        return window.auth.getAuthHeaders();
      }
      const headers = { 'Content-Type': 'application/json' };
      if (this.initData) headers['X-Telegram-Init-Data'] = this.initData;
      return headers;
    },

    loadFromStorage() {
      try {
        const stored = localStorage.getItem('oligobot_user_preferences');
        if (stored) {
          this.preferences = { ...this.preferences, ...JSON.parse(stored) };
        }
        const career = localStorage.getItem('oligobot_user_career');
        if (career) this.career = career;
      } catch (e) {
        console.error('Failed to load user preferences:', e);
      }
    },

    savePreferences() {
      try {
        localStorage.setItem('oligobot_user_preferences', JSON.stringify(this.preferences));
        if (this.career) {
          localStorage.setItem('oligobot_user_career', this.career);
        }
      } catch (e) {
        console.error('Failed to save preferences:', e);
      }
    },

    async initTelegramWebApp() {
      if (!window.Telegram?.WebApp) {
        console.warn('Telegram WebApp not available');
        return;
      }

      const tg = window.Telegram.WebApp;
      tg.ready();
      tg.expand();

      // Get init data for backend authentication
      this.initData = tg.initData;
      this.initDataUnsafe = tg.initDataUnsafe;

      // Set theme from Telegram
      if (tg.colorScheme) {
        this.setTheme(tg.colorScheme === 'dark' ? 'dark' : 'light');
      }

      // Set user from Telegram
      if (tg.initDataUnsafe?.user) {
        this.user = {
          id: tg.initDataUnsafe.user.id,
          username: tg.initDataUnsafe.user.username,
          first_name: tg.initDataUnsafe.user.first_name,
          last_name: tg.initDataUnsafe.user.last_name,
          language_code: tg.initDataUnsafe.user.language_code,
          is_premium: tg.initDataUnsafe.user.is_premium,
          photo_url: tg.initDataUnsafe.user.photo_url
        };
      }
    },

    async fetchProfile() {
      const headers = this._authHeaders();
      if (!headers.Authorization && !headers['X-Telegram-Init-Data']) return;

      this.isLoading = true;
      this.error = null;

      try {
        const response = await fetch('/api/v1/user/profile', {
          method: 'GET',
          headers
        });

        if (!response.ok) throw new Error('Failed to fetch profile');

        const data = await response.json();
        this.profile = data.profile;
        this.subscription = data.subscription;
        this.career = data.career || this.career;
        this.isAdmin = Boolean(data.is_admin || data.profile?.is_admin);
        this.isExpert = Boolean(data.is_expert || data.profile?.is_expert || this.isAdmin);
        if (data.preferences) {
          this.preferences = { ...this.preferences, ...data.preferences };
        }
        window.dispatchEvent(new CustomEvent('user:updated', { detail: data }));
      } catch (e) {
        this.error = e.message;
        console.error('Failed to fetch profile:', e);
      } finally {
        this.isLoading = false;
      }
    },

    async updateProfile(updates) {
      const headers = this._authHeaders();
      if (!headers.Authorization && !headers['X-Telegram-Init-Data']) return false;

      try {
        const response = await fetch('/api/v1/user/profile', {
          method: 'PATCH',
          headers,
          body: JSON.stringify(updates)
        });

        if (!response.ok) throw new Error('Failed to update profile');

        const data = await response.json();
        this.profile = { ...this.profile, ...data.profile };
        window.dispatchEvent(new CustomEvent('user:updated', { detail: data }));
        return true;
      } catch (e) {
        this.error = e.message;
        console.error('Failed to update profile:', e);
        return false;
      }
    },

    async setCareer(careerId) {
      const career = CAREER_OPTIONS.find(c => c.id === careerId);
      if (!career) return false;

      this.career = careerId;
      this.savePreferences();

      const headers = this._authHeaders();
      if (headers.Authorization || headers['X-Telegram-Init-Data']) {
        try {
          await fetch('/api/v1/user/career', {
            method: 'POST',
            headers,
            body: JSON.stringify({ career: careerId })
          });
        } catch (e) {
          console.error('Failed to sync career:', e);
        }
      }

      // Notify other components
      window.dispatchEvent(new CustomEvent('user:career-changed', { detail: { career: careerId } }));
      return true;
    },

    async refreshSubscription() {
      const headers = this._authHeaders();
      if (!headers.Authorization && !headers['X-Telegram-Init-Data']) return;

      try {
        const response = await fetch('/api/v1/user/subscription', { headers });
        if (response.ok) {
          const data = await response.json();
          this.subscription = data.subscription || data;
        }
      } catch (e) {
        console.error('Failed to refresh subscription:', e);
      }
    },

    async fetchPaymentHistory() {
      const headers = this._authHeaders();
      if (!headers.Authorization && !headers['X-Telegram-Init-Data']) return;
      try {
        const response = await fetch('/api/v1/payment/history', { headers });
        if (response.ok) {
          const data = await response.json();
          this.paymentHistory = data.payments || [];
        }
      } catch (e) {
        console.error('Failed to fetch payment history:', e);
      }
    },

    async createPayment(tierId) {
      const headers = this._authHeaders();
      if (!headers.Authorization && !headers['X-Telegram-Init-Data']) return null;

      try {
        const response = await fetch('/api/v1/payment/create', {
          method: 'POST',
          headers,
          body: JSON.stringify({ tier: tierId })
        });

        if (!response.ok) throw new Error('Failed to create payment');

        return await response.json(); // { payment_url, authority }
      } catch (e) {
        this.error = e.message;
        console.error('Failed to create payment:', e);
        return null;
      }
    },

    async verifyPayment(authority) {
      const headers = this._authHeaders();
      if (!headers.Authorization && !headers['X-Telegram-Init-Data']) return false;

      try {
        const response = await fetch('/api/v1/payment/verify', {
          method: 'POST',
          headers,
          body: JSON.stringify({ authority })
        });

        if (!response.ok) return false;

        const data = await response.json();
        if (data.success) {
          await this.refreshSubscription();
          await this.fetchPaymentHistory();
          return true;
        }
        return false;
      } catch (e) {
        console.error('Failed to verify payment:', e);
        return false;
      }
    },

    setPreference(key, value) {
      this.preferences[key] = value;
      this.savePreferences();
      window.dispatchEvent(new CustomEvent('user:preference-changed', { detail: { key, value } }));
    },

    setTheme(theme) {
      this.preferences.theme = theme;
      this.savePreferences();
      document.documentElement.setAttribute('data-theme', theme);
      window.dispatchEvent(new CustomEvent('user:theme-changed', { detail: { theme } }));
    },

    setLanguage(lang) {
      this.preferences.language = lang;
      this.savePreferences();
      localStorage.setItem('oligobot_lang', lang);
      document.documentElement.setAttribute('lang', lang);
      document.documentElement.setAttribute('dir', lang === 'fa' ? 'rtl' : 'ltr');
      window.dispatchEvent(new CustomEvent('user:language-changed', { detail: { lang } }));
    },

    toggleReferences() {
      this.setPreference('showReferences', !this.preferences.showReferences);
    },

    toggleCompactMode() {
      this.setPreference('compactMode', !this.preferences.compactMode);
    },

    getSubscriptionTier(tierId) {
      return SUBSCRIPTION_TIERS[tierId] || SUBSCRIPTION_TIERS.free;
    },

    getAllTiers() {
      return Object.values(SUBSCRIPTION_TIERS);
    },

    getCareerOptions() {
      return CAREER_OPTIONS;
    },

    formatPrice(price) {
      return new Intl.NumberFormat('fa-IR').format(price) + ' تومان';
    },

    getTierBadgeClass() {
      const colors = {
        free: 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300',
        basic: 'bg-sky-100 text-sky-700 dark:bg-sky-900 dark:text-sky-300',
        pro: 'bg-indigo-100 text-indigo-700 dark:bg-indigo-900 dark:text-indigo-300',
        enterprise: 'bg-amber-100 text-amber-700 dark:bg-amber-900 dark:text-amber-300'
      };
      return colors[this.tier] || colors.free;
    }
  });
});

// Export for non-Alpine usage
window.SUBSCRIPTION_TIERS = SUBSCRIPTION_TIERS;
window.CAREER_OPTIONS = CAREER_OPTIONS;
export { SUBSCRIPTION_TIERS, CAREER_OPTIONS };