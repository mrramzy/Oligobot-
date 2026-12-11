/**
 * OLIGOBOT WebApp - UI Store
 * Manages global UI state: sidebars, modals, toasts, loading, etc.
 */

// ==========================================
// Modal Types
// ==========================================

const MODAL_TYPES = {
  SETTINGS: 'settings',
  SUBSCRIPTION: 'subscription',
  CAREER: 'career',
  PROFILE: 'profile',
  IMAGE_UPLOAD: 'imageUpload',
  FILE_UPLOAD: 'fileUpload',
  IMAGE_PREVIEW: 'imagePreview',
  FILE_PREVIEW: 'filePreview',
  CONFIRM: 'confirm',
  SHARE: 'share',
  EXPORT: 'export'
};

// ==========================================
// Toast Types
// ==========================================

const TOAST_TYPES = {
  SUCCESS: 'success',
  ERROR: 'error',
  WARNING: 'warning',
  INFO: 'info'
};

// ==========================================
// UI Store (Alpine.js store)
// ==========================================

document.addEventListener('alpine:init', () => {
  Alpine.store('uiStore', {
    // Navigation Page
    activePage: 'chat', // chat, history, favorites, settings

    // Sidebar State
    sidebarOpen: false,
    sidebarCollapsed: false,

    // Panel State
    referencesOpen: false,
    eadlOpen: false,

    // Modal State
    activeModal: null,
    modalData: null,

    // Toast State
    toasts: [],
    toastIdCounter: 0,

    // Loading State
    globalLoading: false,
    loadingMessage: '',
    loadingProgress: 0,

    // Search/Command Palette
    commandPaletteOpen: false,

    // Onboarding
    showOnboarding: false,
    onboardingStep: 0,

    // Viewport
    viewportWidth: window.innerWidth,
    viewportHeight: window.innerHeight,
    isMobile: window.innerWidth < 768,
    isTablet: window.innerWidth >= 768 && window.innerWidth < 1024,
    isDesktop: window.innerWidth >= 1024,

    // Keyboard Shortcuts
    shortcutsEnabled: true,

    // Computed
    get hasActiveModal() {
      return this.activeModal !== null;
    },

    get hasToasts() {
      return this.toasts.length > 0;
    },

    // Actions
    init() {
      this.setupResizeListener();
      this.setupKeyboardShortcuts();
      this.setupGlobalEvents();
      this.checkOnboarding();
    },

    setupGlobalEvents() {
      window.addEventListener('toast', (e) => {
        if (e.detail) this.showToast(e.detail);
      });
      window.addEventListener('modal:open', (e) => {
        const name = e.detail?.name;
        const map = {
          'career-selector': MODAL_TYPES.CAREER,
          'image-upload': MODAL_TYPES.IMAGE_UPLOAD,
          'file-upload': MODAL_TYPES.FILE_UPLOAD
        };
        if (name) this.openModal(map[name] || name, e.detail?.data || null);
      });
      window.addEventListener('modal:close', () => this.closeModal());
      window.addEventListener('image-upload:open', () => this.openModal(MODAL_TYPES.IMAGE_UPLOAD));
      window.addEventListener('file-upload:open', () => this.openModal(MODAL_TYPES.FILE_UPLOAD));
      window.addEventListener('ui:open-references', () => this.openReferences());
      window.addEventListener('ui:close-references', () => this.closeReferences());
      window.addEventListener('references:open', () => this.openReferences());
      window.addEventListener('references:close', () => this.closeReferences());
      window.addEventListener('ui:open-eadl', () => this.openEADL());
      window.addEventListener('ui:close-eadl', () => this.closeEADL());
      window.addEventListener('eadl:open', () => this.openEADL());
      window.addEventListener('eadl:close', () => this.closeEADL());
      window.addEventListener('sidebar:open-left', () => this.openSidebar());
      window.addEventListener('sidebar:close-left', () => this.closeSidebar());
      window.addEventListener('sidebar:toggle-left', () => this.toggleSidebar());
      window.addEventListener('nav:changed', (e) => {
        const page = e.detail?.page;
        if (!page) return;
        if (page === 'eadl') {
          this.openEADL();
        } else if (page === 'settings') {
          this.activePage = 'settings';
        } else {
          this.activePage = page;
        }
      });
    },

    setupResizeListener() {
      let resizeTimeout;
      window.addEventListener('resize', () => {
        clearTimeout(resizeTimeout);
        resizeTimeout = setTimeout(() => {
          this.viewportWidth = window.innerWidth;
          this.viewportHeight = window.innerHeight;
          this.isMobile = window.innerWidth < 768;
          this.isTablet = window.innerWidth >= 768 && window.innerWidth < 1024;
          this.isDesktop = window.innerWidth >= 1024;

          // Auto-close sidebar on mobile resize to desktop
          if (this.isDesktop && this.sidebarOpen) {
            this.closeSidebar();
          }
        }, 100);
      });
    },

    setupKeyboardShortcuts() {
      document.addEventListener('keydown', (e) => {
        if (!this.shortcutsEnabled) return;
        if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA' || e.target.isContentEditable) return;

        // Ctrl/Cmd + K: Command palette
        if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
          e.preventDefault();
          this.toggleCommandPalette();
        }

        // Ctrl/Cmd + B: Toggle sidebar
        if ((e.ctrlKey || e.metaKey) && e.key === 'b') {
          e.preventDefault();
          this.toggleSidebar();
        }

        // Escape: Close modals/panels
        if (e.key === 'Escape') {
          if (this.activeModal) {
            this.closeModal();
          } else if (this.referencesOpen) {
            this.closeReferences();
          } else if (this.eadlOpen) {
            this.closeEADL();
          } else if (this.sidebarOpen && this.isMobile) {
            this.closeSidebar();
          } else if (this.commandPaletteOpen) {
            this.closeCommandPalette();
          }
        }

        // Ctrl/Cmd + Enter: Send message (in chat)
        if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
          window.dispatchEvent(new CustomEvent('chat:send'));
        }

        // Slash: Focus input (if not in input)
        if (e.key === '/' && !e.ctrlKey && !e.metaKey) {
          window.dispatchEvent(new CustomEvent('chat:focus-input'));
        }
      });
    },

    checkOnboarding() {
      const completed = localStorage.getItem('oligobot_onboarding_completed');
      if (!completed) {
        this.showOnboarding = true;
        this.onboardingStep = 0;
      }
    },

    completeOnboarding() {
      this.showOnboarding = false;
      this.onboardingStep = 0;
      localStorage.setItem('oligobot_onboarding_completed', 'true');
    },

    nextOnboardingStep() {
      this.onboardingStep++;
    },

    prevOnboardingStep() {
      this.onboardingStep = Math.max(0, this.onboardingStep - 1);
    },

    // ==========================================
    // Sidebar Actions
    // ==========================================

    toggleSidebar() {
      if (this.isMobile) {
        this.sidebarOpen = !this.sidebarOpen;
      } else {
        this.sidebarCollapsed = !this.sidebarCollapsed;
      }
    },

    openSidebar() {
      this.sidebarOpen = true;
    },

    closeSidebar() {
      this.sidebarOpen = false;
    },

    toggleSidebarCollapse() {
      this.sidebarCollapsed = !this.sidebarCollapsed;
    },

    // ==========================================
    // References Panel
    // ==========================================

    toggleReferences() {
      this.referencesOpen = !this.referencesOpen;
      if (this.referencesOpen) this.closeEADL();
    },

    openReferences() {
      this.referencesOpen = true;
      this.closeEADL();
    },

    closeReferences() {
      this.referencesOpen = false;
    },

    // ==========================================
    // EADL Panel
    // ==========================================

    toggleEADL() {
      this.eadlOpen = !this.eadlOpen;
      if (this.eadlOpen) this.closeReferences();
    },

    openEADL() {
      this.eadlOpen = true;
      this.closeReferences();
    },

    closeEADL() {
      this.eadlOpen = false;
    },

    // ==========================================
    // Modal Actions
    // ==========================================

    /**
     * Open a modal
     * @param {string} type - Modal type from MODAL_TYPES
     * @param {Object} [data] - Data to pass to modal
     */
    openModal(type, data = null) {
      this.activeModal = type;
      this.modalData = data;
      document.body.style.overflow = 'hidden';

      // Focus management
      setTimeout(() => {
        const modal = document.querySelector('.modal-overlay.open');
        if (modal) {
          const focusable = modal.querySelector('button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])');
          if (focusable) focusable.focus();
        }
      }, 50);
    },

    closeModal() {
      this.activeModal = null;
      this.modalData = null;
      document.body.style.overflow = '';
    },

    // Convenience methods
    openSettings() { this.openModal(MODAL_TYPES.SETTINGS); },
    openSubscription() { this.openModal(MODAL_TYPES.SUBSCRIPTION); },
    openCareer() { this.openModal(MODAL_TYPES.CAREER); },
    openImagePreview(src, alt) { this.openModal(MODAL_TYPES.IMAGE_PREVIEW, { src, alt }); },
    openFilePreview(file) { this.openModal(MODAL_TYPES.FILE_PREVIEW, { file }); },

    /**
     * Show confirmation dialog
     * @param {Object} options
     * @returns {Promise<boolean>}
     */
    confirm(options = {}) {
      return new Promise((resolve) => {
        this.openModal(MODAL_TYPES.CONFIRM, {
          title: options.title || 'تایید',
          message: options.message || 'آیا مطمئن هستید؟',
          confirmText: options.confirmText || 'تایید',
          cancelText: options.cancelText || 'انصراف',
          variant: options.variant || 'danger', // danger, primary, warning
          onConfirm: () => {
            this.closeModal();
            resolve(true);
          },
          onCancel: () => {
            this.closeModal();
            resolve(false);
          }
        });
      });
    },

    // ==========================================
    // Toast Actions
    // ==========================================

    /**
     * Show a toast notification
     * @param {Object} options
     * @returns {string} Toast ID
     */
    showToast(options = {}) {
      const id = 'toast-' + ++this.toastIdCounter;
      const toast = {
        id,
        type: options.type || TOAST_TYPES.INFO,
        title: options.title || '',
        message: options.message || '',
        duration: options.duration ?? 5000,
        persistent: options.persistent || false,
        action: options.action || null
      };

      this.toasts.push(toast);

      // Auto dismiss
      if (!toast.persistent && toast.duration > 0) {
        setTimeout(() => this.dismissToast(id), toast.duration);
      }

      return id;
    },

    dismissToast(id) {
      const index = this.toasts.findIndex(t => t.id === id);
      if (index !== -1) {
        // Trigger removal animation
        this.toasts[index]._removing = true;
        setTimeout(() => {
          this.toasts.splice(index, 1);
        }, 300);
      }
    },

    clearToasts() {
      this.toasts = [];
    },

    // Convenience methods
    success(message, title = 'موفقیت') {
      return this.showToast({ type: TOAST_TYPES.SUCCESS, title, message });
    },

    error(message, title = 'خطا') {
      return this.showToast({ type: TOAST_TYPES.ERROR, title, message, duration: 8000 });
    },

    warning(message, title = 'هشدار') {
      return this.showToast({ type: TOAST_TYPES.WARNING, title, message, duration: 6000 });
    },

    info(message, title = 'اطلاعات') {
      return this.showToast({ type: TOAST_TYPES.INFO, title, message });
    },

    // ==========================================
    // Loading Actions
    // ==========================================

    setLoading(loading, message = '', progress = 0) {
      this.globalLoading = loading;
      this.loadingMessage = message;
      this.loadingProgress = progress;
    },

    showLoading(message = 'در حال پردازش...') {
      this.setLoading(true, message, 0);
    },

    hideLoading() {
      this.setLoading(false, '', 0);
    },

    updateLoadingProgress(progress, message) {
      this.loadingProgress = Math.max(0, Math.min(100, progress));
      if (message) this.loadingMessage = message;
    },

    // ==========================================
    // Command Palette
    // ==========================================

    toggleCommandPalette() {
      this.commandPaletteOpen = !this.commandPaletteOpen;
    },

    openCommandPalette() {
      this.commandPaletteOpen = true;
    },

    closeCommandPalette() {
      this.commandPaletteOpen = false;
    },

    // ==========================================
    // Keyboard Shortcuts
    // ==========================================

    enableShortcuts() {
      this.shortcutsEnabled = true;
    },

    disableShortcuts() {
      this.shortcutsEnabled = false;
    },

    // ==========================================
    // Utility
    // ==========================================

    /**
     * Execute callback when DOM is ready
     * @param {Function} callback
     */
    nextTick(callback) {
      requestAnimationFrame(() => requestAnimationFrame(callback));
    },

    /**
     * Scroll element into view smoothly
     * @param {HTMLElement} element
     */
    scrollIntoView(element) {
      if (element) {
        element.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      }
    },

    /**
     * Copy text to clipboard with toast feedback
     * @param {string} text
     * @param {string} [successMessage='کپی شد']
     */
    async copyToClipboard(text, successMessage = 'کپی شد') {
      try {
        await navigator.clipboard.writeText(text);
        this.success(successMessage);
        return true;
      } catch (e) {
        this.error('کپی ناموفق بود');
        return false;
      }
    }
  });
});

// Export for non-Alpine usage
export { MODAL_TYPES, TOAST_TYPES };