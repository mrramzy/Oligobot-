/**
 * OLIGOBOT WebApp - Main Application Entry Point
 * Initializes Alpine.js, registers components, handles app lifecycle
 */

// ==========================================
// Global Configuration
// ==========================================

window.OLIGOBOT_CONFIG = {
  version: '10.0.0-beta',
  buildDate: '2026-01-15',
  apiBase: '/api/v1',
  features: {
    streaming: true,
    imageUpload: true,
    fileUpload: true,
    eadl: true,
    offline: true,
    pushNotifications: true,
    backgroundSync: true
  },
  limits: {
    maxImageSize: 10 * 1024 * 1024, // 10MB
    maxFileSize: 25 * 1024 * 1024,  // 25MB
    maxImagesPerMessage: 5,
    maxFilesPerMessage: 3,
    messageMaxLength: 8000
  },
  theme: {
    default: 'system',
    storageKey: 'oligobot_theme'
  }
};

// ==========================================
// Alpine.js Global Configuration
// ==========================================

document.addEventListener('alpine:init', () => {
  // Global Alpine store for app state
  Alpine.store('app', {
    // App state
    isReady: false,
    isOnline: navigator.onLine,
    isInstallable: false,
    installPrompt: null,

    // UI state
    sidebarLeftOpen: false,
    sidebarRightOpen: false,
    sidebarRightPanel: 'references', // references, eadl

    // Telegram WebApp
    tg: null,
    tgUser: null,
    tgInitData: null,

    // Initialize app
    async init() {
      // Initialize stores
      Alpine.store('uiStore')?.init?.();
      Alpine.store('chatStore')?.init?.();
      await Alpine.store('userStore')?.init?.();

      // Initialize Telegram WebApp
      this.initTelegram();

      // Setup online/offline listeners
      this.setupNetworkListeners();

      // Setup PWA install prompt
      this.setupInstallPrompt();

      // Setup keyboard shortcuts
      this.setupKeyboardShortcuts();

      // Setup service worker
      await this.setupServiceWorker();

      // Load user preferences
      this.loadPreferences();

      // Initialize auth & profile
      await this.initAuth();

      // Handle URL shortcuts & payment callbacks
      await this.handleUrlActions();

      // Mark ready
      this.isReady = true;

      // Dispatch ready event
      window.dispatchEvent(new CustomEvent('app:ready'));

      console.log('[OLIGOBOT] App initialized');
    },

    async handleUrlActions() {
      const params = new URLSearchParams(window.location.search);
      const action = params.get('action');
      const ui = Alpine.store('uiStore');
      if (action === 'new') {
        Alpine.store('chatStore')?.clearMessages();
      } else if (action === 'image') {
        ui?.openModal('imageUpload');
      } else if (action === 'subscription') {
        ui?.openSubscription();
      }

      if (params.get('payment_callback') === '1' && params.get('Authority')) {
        const authority = params.get('Authority');
        const status = params.get('Status');
        if (status === 'OK') {
          const ok = await Alpine.store('userStore')?.verifyPayment(authority);
          ui?.showToast({
            type: ok ? 'success' : 'error',
            message: ok ? 'پرداخت با موفقیت تایید و اشتراک فعال شد' : 'تایید پرداخت ناموفق بود'
          });
        }
        window.history.replaceState({}, '', '/');
      }
    },

    // Telegram WebApp initialization
    initTelegram() {
      if (window.Telegram?.WebApp) {
        this.tg = window.Telegram.WebApp;
        this.tgUser = this.tg.initDataUnsafe?.user || null;
        this.tgInitData = this.tg.initData || null;

        // Configure Telegram WebApp
        this.tg.ready();
        this.tg.expand();

        // Set theme colors
        this.applyTelegramTheme();

        // Handle back button
        this.tg.onEvent('backButtonClicked', () => {
          const ui = Alpine.store('uiStore');
          if (ui?.sidebarOpen) {
            ui.closeSidebar();
          } else if (ui?.referencesOpen) {
            ui.closeReferences();
          } else if (ui?.eadlOpen) {
            ui.closeEADL();
          } else if (ui?.activeModal) {
            ui.closeModal();
          } else {
            this.tg.close();
          }
        });

        // Handle main button
        this.tg.onEvent('mainButtonClicked', () => {
          window.dispatchEvent(new CustomEvent('tg:main-button'));
        });

        // Handle settings button
        this.tg.onEvent('settingsButtonClicked', () => {
          Alpine.store('uiStore')?.openSidebar();
        });

        console.log('[OLIGOBOT] Telegram WebApp initialized');
      } else {
        console.warn('[OLIGOBOT] Telegram WebApp not available (running in browser)');
        // Simulate for development
        if (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1') {
          this.tgUser = { id: 123456789, first_name: 'Test', username: 'testuser', language_code: 'fa' };
        }
      }
    },

    // Apply Telegram theme colors to CSS variables
    applyTelegramTheme() {
      if (!this.tg) return;

      const themeParams = this.tg.themeParams;
      if (!themeParams) return;

      const root = document.documentElement;

      // Map Telegram theme params to our CSS variables
      if (themeParams.bg_color) root.style.setProperty('--tg-bg-color', themeParams.bg_color);
      if (themeParams.text_color) root.style.setProperty('--tg-text-color', themeParams.text_color);
      if (themeParams.hint_color) root.style.setProperty('--tg-hint-color', themeParams.hint_color);
      if (themeParams.link_color) root.style.setProperty('--tg-link-color', themeParams.link_color);
      if (themeParams.button_color) root.style.setProperty('--tg-button-color', themeParams.button_color);
      if (themeParams.button_text_color) root.style.setProperty('--tg-button-text-color', themeParams.button_text_color);
      if (themeParams.secondary_bg_color) root.style.setProperty('--tg-secondary-bg-color', themeParams.secondary_bg_color);
    },

    // Network listeners
    setupNetworkListeners() {
      window.addEventListener('online', () => {
        this.isOnline = true;
        Alpine.store('uiStore')?.success('اتصال برقرار شد');
        window.dispatchEvent(new CustomEvent('app:online'));
      });

      window.addEventListener('offline', () => {
        this.isOnline = false;
        Alpine.store('uiStore')?.warning('شما آفلاین هستید. برخی امکانات محدود می‌باشند.');
        window.dispatchEvent(new CustomEvent('app:offline'));
      });
    },

    // PWA install prompt
    setupInstallPrompt() {
      window.addEventListener('beforeinstallprompt', (e) => {
        e.preventDefault();
        this.installPrompt = e;
        this.isInstallable = true;
      });

      window.addEventListener('appinstalled', () => {
        this.isInstallable = false;
        this.installPrompt = null;
        Alpine.store('uiStore')?.success('برنامه نصب شد!');
      });
    },

    async installApp() {
      if (!this.installPrompt) return false;

      try {
        await this.installPrompt.prompt();
        const { outcome } = await this.installPrompt.userChoice;
        if (outcome === 'accepted') {
          Alpine.store('uiStore')?.success('برنامه در حال نصب است...');
        }
        this.installPrompt = null;
        this.isInstallable = false;
        return outcome === 'accepted';
      } catch (err) {
        console.error('Install failed:', err);
        return false;
      }
    },

    // Keyboard shortcuts
    setupKeyboardShortcuts() {
      document.addEventListener('keydown', (e) => {
        // Don't trigger shortcuts when typing in inputs
        if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA' || e.target.isContentEditable) {
          return;
        }

        // Ctrl/Cmd + K: Focus search/input
        if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
          e.preventDefault();
          window.dispatchEvent(new CustomEvent('chat:focus-input'));
        }

        // Ctrl/Cmd + Shift + L: Toggle left sidebar
        if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key === 'L') {
          e.preventDefault();
          this.toggleSidebar('left');
        }

        // Ctrl/Cmd + Shift + R: Toggle right sidebar
        if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key === 'R') {
          e.preventDefault();
          this.toggleSidebar('right');
        }

        // Escape: Close modals/sidebars
        if (e.key === 'Escape') {
          const ui = Alpine.store('uiStore');
          if (ui?.activeModal) ui.closeModal();
          else if (ui?.sidebarOpen) ui.closeSidebar();
          else if (ui?.referencesOpen) ui.closeReferences();
          else if (ui?.eadlOpen) ui.closeEADL();
        }

        // Ctrl/Cmd + Enter: Send message (when chat focused)
        if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
          window.dispatchEvent(new CustomEvent('chat:send'));
        }

        // Number keys 1-5: Navigation (with Ctrl/Cmd)
        if ((e.ctrlKey || e.metaKey) && e.key >= '1' && e.key <= '5') {
          e.preventDefault();
          const pages = ['chat', 'history', 'favorites', 'eadl', 'settings'];
          const page = pages[parseInt(e.key) - 1];
          const uStore = Alpine.store('userStore');
          if (page === 'eadl' && !uStore?.isAdmin && !uStore?.isExpert) return;
          window.dispatchEvent(new CustomEvent('nav:go', { detail: { page } }));
        }
      });
    },

    // Service Worker
    async setupServiceWorker() {
      if ('serviceWorker' in navigator) {
        try {
          const registration = await navigator.serviceWorker.register('/sw.js');
          console.log('[OLIGOBOT] Service Worker registered:', registration.scope);

          // Check for updates
          registration.addEventListener('updatefound', () => {
            const newWorker = registration.installing;
            newWorker.addEventListener('statechange', () => {
              if (newWorker.state === 'installed' && navigator.serviceWorker.controller) {
                Alpine.store('uiStore')?.showToast({
                  type: 'info',
                  message: 'نسخه جدید موجود است',
                  action: { label: 'به‌روزرسانی', onClick: () => window.location.reload() }
                });
              }
            });
          });
        } catch (err) {
          console.error('[OLIGOBOT] Service Worker registration failed:', err);
        }
      }
    },

    // Load user preferences
    loadPreferences() {
      try {
        const prefs = localStorage.getItem('oligobot_preferences');
        const userStore = Alpine.store('userStore');
        if (prefs && userStore) {
          const parsed = JSON.parse(prefs);
          userStore.preferences = { ...userStore.preferences, ...parsed };
        }
      } catch (err) {
        console.error('Failed to load preferences:', err);
      }
    },

    // Initialize authentication
    async initAuth() {
      try {
        const { auth } = await import('./auth.js');
        const result = await auth.initTelegramAuth();
        const userStore = Alpine.store('userStore');

        if (result.success) {
          console.log('[OLIGOBOT] Auth initialized');
          if (result.user && userStore && !userStore.user) {
            userStore.user = result.user;
          }
          if (userStore) {
            await userStore.fetchProfile();
          }
        } else {
          console.warn('[OLIGOBOT] Auth failed:', result.error);
          if (userStore && this.tgUser) {
            userStore.user = this.tgUser;
            await userStore.fetchProfile();
          }
        }
      } catch (err) {
        console.error('[OLIGOBOT] Auth init error:', err);
      }
    },

    // Sidebar controls
    toggleSidebar(side) {
      if (side === 'left') {
        this.sidebarLeftOpen = !this.sidebarLeftOpen;
        if (this.sidebarLeftOpen) this.sidebarRightOpen = false;
      } else if (side === 'right') {
        this.sidebarRightOpen = !this.sidebarRightOpen;
        if (this.sidebarRightOpen) this.sidebarLeftOpen = false;
      }
    },

    closeSidebars() {
      this.sidebarLeftOpen = false;
      this.sidebarRightOpen = false;
    },

    openRightSidebar(panel = 'references') {
      this.sidebarRightPanel = panel;
      this.sidebarRightOpen = true;
      this.sidebarLeftOpen = false;
    },

    // Theme
    get theme() {
      return localStorage.getItem(window.OLIGOBOT_CONFIG.theme.storageKey) || 'system';
    },

    set theme(value) {
      localStorage.setItem(window.OLIGOBOT_CONFIG.theme.storageKey, value);
      this.applyTheme(value);
    },

    applyTheme(theme) {
      const root = document.documentElement;
      if (theme === 'system') {
        const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
        root.setAttribute('data-theme', prefersDark ? 'dark' : 'light');
      } else {
        root.setAttribute('data-theme', theme);
      }
    }
  });

  // Initialize theme on load
  const savedTheme = localStorage.getItem(window.OLIGOBOT_CONFIG.theme.storageKey) || 'system';
  const root = document.documentElement;
  if (savedTheme === 'system') {
    const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
    root.setAttribute('data-theme', prefersDark ? 'dark' : 'light');
  } else {
    root.setAttribute('data-theme', savedTheme);
  }

  // Listen for system theme changes
  window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', (e) => {
    const savedTheme = localStorage.getItem(window.OLIGOBOT_CONFIG.theme.storageKey);
    if (!savedTheme || savedTheme === 'system') {
      root.setAttribute('data-theme', e.matches ? 'dark' : 'light');
    }
  });
});

// ==========================================
// Main App Component
// ==========================================

document.addEventListener('alpine:init', () => {
  Alpine.data('app', () => ({
    init() {
      // Initialize app store
      this.$store.app.init();

      // Listen for app events
      window.addEventListener('app:ready', () => {
        // Hide loading screen
        const loader = document.getElementById('app-loader');
        if (loader) loader.style.display = 'none';
      });

      // Handle sidebar events
      window.addEventListener('sidebar:open-left', () => this.$store.app.sidebarLeftOpen = true);
      window.addEventListener('sidebar:close-left', () => this.$store.app.sidebarLeftOpen = false);
      window.addEventListener('sidebar:open-right', (e) => {
        this.$store.app.openRightSidebar(e.detail?.panel);
      });
      window.addEventListener('sidebar:close-right', () => this.$store.app.sidebarRightOpen = false);
      window.addEventListener('sidebar:toggle-left', () => this.$store.app.toggleSidebar('left'));
      window.addEventListener('sidebar:toggle-right', () => this.$store.app.toggleSidebar('right'));
    }
  }));
});

// ==========================================
// Global Event Helpers (for inline use)
// ==========================================

window.oligobot = {
  // Toast
  toast: (options) => window.dispatchEvent(new CustomEvent('toast', { detail: options })),

  // Modals
  openModal: (name, data) => window.dispatchEvent(new CustomEvent('modal:open', { detail: { name, data } })),
  closeModal: () => window.dispatchEvent(new CustomEvent('modal:close')),

  // Sidebars
  openLeftSidebar: () => window.dispatchEvent(new CustomEvent('sidebar:open-left')),
  closeLeftSidebar: () => window.dispatchEvent(new CustomEvent('sidebar:close-left')),
  openRightSidebar: (panel) => window.dispatchEvent(new CustomEvent('sidebar:open-right', { detail: { panel } })),
  closeRightSidebar: () => window.dispatchEvent(new CustomEvent('sidebar:close-right')),

  // Navigation
  navigate: (page) => window.dispatchEvent(new CustomEvent('nav:go', { detail: { page } })),

  // Chat
  focusChat: () => window.dispatchEvent(new CustomEvent('chat:focus-input')),
  sendMessage: () => window.dispatchEvent(new CustomEvent('chat:send')),

  // References
  showReferences: (messageId, references, eadlMeta) =>
    window.dispatchEvent(new CustomEvent('references:update', { detail: { messageId, references, eadlMeta } })),
  closeReferences: () => window.dispatchEvent(new CustomEvent('references:close')),

  // EADL
  openEADL: () => window.dispatchEvent(new CustomEvent('eadl:open')),
  closeEADL: () => window.dispatchEvent(new CustomEvent('eadl:close')),

  // Theme
  setTheme: (theme) => {
    localStorage.setItem('oligobot_theme', theme);
    const root = document.documentElement;
    if (theme === 'system') {
      const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
      root.setAttribute('data-theme', prefersDark ? 'dark' : 'light');
    } else {
      root.setAttribute('data-theme', theme);
    }
  },

  getTheme: () => localStorage.getItem('oligobot_theme') || 'system'
};

// ==========================================
// Auto-initialize when DOM ready
// ==========================================

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', () => {
    // Alpine will auto-initialize components with x-data
  });
} else {
  // Already loaded
}

console.log('[OLIGOBOT] App module loaded');