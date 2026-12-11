/**
 * OLIGOBOT WebApp - Sidebar Components
 * Left sidebar (navigation), Right sidebar (references/EADL), User menu
 */

import { formatRelativeJalali } from './utils/date.js';

// ==========================================
// Left Sidebar - Navigation
// ==========================================

document.addEventListener('alpine:init', () => {
  // Sidebar Header
  Alpine.data('sidebarHeader', () => ({
    init() {
      // Reactivity handled by Alpine store
    },

    get user() {
      return this.$store.userStore.profile;
    },

    get subscription() {
      return this.$store.userStore.subscription;
    },

    get isPremium() {
      return this.subscription?.tier && this.subscription.tier !== 'free';
    },

    get tierLabel() {
      const tiers = {
        free: 'رایگان',
        basic: 'پایه',
        pro: 'حرفه‌ای',
        enterprise: 'سازمانی',
        trial: 'آزمایشی'
      };
      return tiers[this.subscription?.tier] || 'رایگان';
    },

    get tierColor() {
      const colors = {
        free: 'var(--color-text-tertiary)',
        basic: 'var(--color-primary)',
        pro: 'var(--color-primary)',
        enterprise: 'var(--color-accent)',
        trial: 'var(--color-warning)'
      };
      return colors[this.subscription?.tier] || 'var(--color-text-tertiary)';
    },

    get usagePercent() {
      if (!this.subscription || this.subscription.tier === 'enterprise') return 0;
      const used = this.subscription.used_queries || 0;
      const limit = this.subscription.query_limit || 10;
      return Math.min((used / limit) * 100, 100);
    },

    openProfile() {
      this.$store.uiStore.closeSidebar();
      this.$store.uiStore.openModal('profile');
    },

    openSubscription() {
      this.$store.uiStore.closeSidebar();
      this.$store.uiStore.openSubscription();
    },

    openCareerSelector() {
      this.$store.uiStore.closeSidebar();
      this.$store.uiStore.openCareer();
    }
  }));

  // Sidebar Navigation
  Alpine.data('sidebarNav', () => ({
    activeItem: 'chat',

    navItems: [
      { id: 'chat', label: 'چت', icon: 'chat', shortcut: '1' },
      { id: 'history', label: 'تاریخچه', icon: 'history', shortcut: '2' },
      { id: 'favorites', label: 'مورد علاقه', icon: 'star', shortcut: '3' },
      { id: 'eadl', label: 'پنل کارشناس', icon: 'shield', shortcut: '4', admin: true },
      { id: 'settings', label: 'تنظیمات', icon: 'settings', shortcut: '5' }
    ],

    init() {
      window.addEventListener('nav:go', (e) => this.setActive(e.detail.page));
    },

    setActive(itemId) {
      if (itemId === 'eadl' && !this.canAccessEADL()) {
        this.$store.uiStore.openEADL();
        this.$store.uiStore.closeSidebar();
        return;
      }
      this.activeItem = itemId;
      window.dispatchEvent(new CustomEvent('nav:changed', { detail: { page: itemId } }));
      this.$store.uiStore.closeSidebar();
    },

    newChat() {
      this.$store.chatStore.clearMessages();
      this.setActive('chat');
      window.dispatchEvent(new CustomEvent('chat:focus-input'));
    },

    canAccessEADL() {
      return this.$store.userStore.isAdmin || this.$store.userStore.isExpert;
    },

    isAdmin() {
      return this.$store.userStore.isAdmin;
    }
  }));

  // Sidebar Footer
  Alpine.data('sidebarFooter', () => ({
    version: '10.0.0-beta',
    buildDate: '2026-01-15',

    links: [
      { label: 'راهنما', href: 'https://docs.oligobot.ir', external: true },
      { label: 'پشتیبانی', href: 'https://t.me/oligobot_support', external: true },
      { label: 'حریم خصوصی', href: 'https://oligobot.ir/privacy', external: true },
      { label: 'شرایط استفاده', href: 'https://oligobot.ir/terms', external: true }
    ],

    openLink(href, external) {
      if (external) {
        window.open(href, '_blank', 'noopener,noreferrer');
      } else {
        window.location.href = href;
      }
    }
  }));

  // ==========================================
  // User Menu (Top Right)
  // ==========================================

  Alpine.data('userMenu', () => ({
    isOpen: false,

    init() {
      // Close on outside click
      document.addEventListener('click', (e) => {
        if (this.isOpen && !e.target.closest('[x-data="userMenu"]')) {
          this.isOpen = false;
        }
      });

      // Close on escape
      document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') this.isOpen = false;
      });
    },

    toggle() {
      this.isOpen = !this.isOpen;
    },

    close() {
      this.isOpen = false;
    },

    get user() {
      return this.$store.userStore.profile;
    },

    get subscription() {
      return this.$store.userStore.subscription;
    },

    get career() {
      return this.$store.userStore.careerConfig;
    },

    openProfile() {
      this.close();
      this.$dispatch('modal:open', { name: 'profile' });
    },

    openSettings() {
      this.close();
      this.$dispatch('modal:open', { name: 'settings' });
    },

    openSubscription() {
      this.close();
      this.$dispatch('modal:open', { name: 'subscription' });
    },

    openCareerSelector() {
      this.close();
      this.$dispatch('modal:open', { name: 'career-selector' });
    },

    async logout() {
      this.close();
      const { auth } = await import('./auth.js');
      auth.logout();
    }
  }));
});