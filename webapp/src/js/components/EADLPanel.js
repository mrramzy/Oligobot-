/**
 * OLIGOBOT WebApp - EADL Panel Component
 * Expert Advisory & Diagnostic Layer panel for expert review
 */

document.addEventListener('alpine:init', () => {
  Alpine.data('eadlPanel', () => ({
    // State
    pendingCases: [],
    currentCase: null,
    isLoading: false,
    error: null,
    userRole: 'user', // 'expert', 'admin', 'user'
    showCorrectionModal: false,
    correctionText: '',
    stats: {
      pending: 0,
      reviewed: 0,
      consensus: 0
    },

    init() {
      this.determineRole();
      if (this.userRole === 'expert' || this.userRole === 'admin') {
        this.loadPendingCases();
        this.loadStats();
      }

      window.addEventListener('user:updated', () => {
        this.determineRole();
        if (this.userRole === 'expert' || this.userRole === 'admin') {
          this.loadPendingCases();
          this.loadStats();
        }
      });

      // Listen for events
      window.addEventListener('eadl:open', () => this.open());
      window.addEventListener('eadl:close', () => this.close());
      window.addEventListener('eadl:refresh', () => this.loadPendingCases());
      window.addEventListener('eadl:case-updated', (e) => this.handleCaseUpdated(e.detail));
    },

    determineRole() {
      const userStore = Alpine.store('userStore');
      if (userStore?.isAdmin) {
        this.userRole = 'admin';
      } else if (userStore?.isExpert) {
        this.userRole = 'expert';
      } else {
        this.userRole = 'user';
      }
    },

    async loadPendingCases() {
      if (this.userRole === 'user') return;

      this.isLoading = true;
      this.error = null;

      try {
        const response = await fetch('/api/v1/eadl/pending', {
          headers: this.getAuthHeaders()
        });

        if (!response.ok) throw new Error('بارگذاری کیس‌ها ناموفق بود');

        const data = await response.json();
        this.pendingCases = data.cases || [];
        this.stats.pending = this.pendingCases.length;
      } catch (err) {
        this.error = err.message;
        console.error('Failed to load EADL cases:', err);
      } finally {
        this.isLoading = false;
      }
    },

    async loadStats() {
      try {
        const response = await fetch('/api/v1/eadl/stats', {
          headers: this.getAuthHeaders()
        });
        if (response.ok) {
          const data = await response.json();
          this.stats = { ...this.stats, ...data };
        }
      } catch (err) {
        console.warn('Failed to load EADL stats:', err);
      }
    },

    async viewCase(caseId) {
      this.isLoading = true;
      try {
        const response = await fetch(`/api/v1/eadl/cases/${caseId}`, {
          headers: this.getAuthHeaders()
        });

        if (!response.ok) throw new Error('بارگذاری کیس ناموفق بود');

        const data = await response.json();
        this.currentCase = data.case;
        this.open();
      } catch (err) {
        this.error = err.message;
        this.$dispatch('toast', { type: 'error', message: err.message });
      } finally {
        this.isLoading = false;
      }
    },

    async submitReview(caseId, verdict, comment = '') {
      if (!['APPROVE', 'REJECT', 'CORRECT'].includes(verdict)) return false;

      this.isLoading = true;
      try {
        const response = await fetch(`/api/v1/eadl/cases/${caseId}/review`, {
          method: 'POST',
          headers: { ...this.getAuthHeaders(), 'Content-Type': 'application/json' },
          body: JSON.stringify({ verdict, comment })
        });

        if (!response.ok) throw new Error('ثبت نظر ناموفق بود');

        this.$dispatch('toast', {
          type: 'success',
          message: verdict === 'APPROVE' ? 'کیس تایید شد' : verdict === 'REJECT' ? 'کیس رد شد' : 'اصلاحیه ثبت شد'
        });

        this.closeCase();
        this.loadPendingCases();
        this.loadStats();
        return true;
      } catch (err) {
        this.error = err.message;
        this.$dispatch('toast', { type: 'error', message: err.message });
        return false;
      } finally {
        this.isLoading = false;
      }
    },

    closeCase() {
      this.currentCase = null;
    },

    open() {
      this.$dispatch('ui:open-eadl');
    },

    close() {
      this.closeCase();
      this.$dispatch('ui:close-eadl');
    },

    handleCaseUpdated({ caseId, verdict }) {
      // Remove from pending
      this.pendingCases = this.pendingCases.filter(c => c.id !== caseId);
      this.stats.pending = this.pendingCases.length;

      if (verdict === 'APPROVE') this.stats.consensus++;
      this.stats.reviewed++;
    },

    async submitCorrection() {
      if (!this.currentCase || !this.correctionText.trim()) return;
      const ok = await this.submitReview(this.currentCase.id, 'CORRECT', this.correctionText.trim());
      if (ok) {
        this.correctionText = '';
        this.showCorrectionModal = false;
      }
    },

    async requestAccess() {
      this.isLoading = true;
      try {
        const userStore = Alpine.store('userStore');
        const response = await fetch('/api/v1/eadl/request-access', {
          method: 'POST',
          headers: { ...this.getAuthHeaders(), 'Content-Type': 'application/json' },
          body: JSON.stringify({
            name: userStore?.displayName || 'کاربر',
            career: userStore?.career || 'mls'
          })
        });
        const data = await response.json();
        this.$dispatch('toast', {
          type: data.success ? 'success' : 'info',
          message: data.message || 'درخواست ارسال شد'
        });
      } catch (err) {
        this.$dispatch('toast', { type: 'error', message: 'ارسال درخواست ناموفق بود' });
      } finally {
        this.isLoading = false;
      }
    },

    getAuthHeaders() {
      if (window.auth?.getAuthHeaders) {
        const h = window.auth.getAuthHeaders();
        delete h['Content-Type'];
        return h;
      }
      const userStore = Alpine.store('userStore');
      return {
        'X-Telegram-Init-Data': userStore?.initData || ''
      };
    },

    formatDate(timestamp) {
      if (!timestamp) return '';
      return new Date(timestamp).toLocaleString('fa-IR', {
        weekday: 'short',
        day: 'numeric',
        month: 'short',
        hour: '2-digit',
        minute: '2-digit'
      });
    },

    getDomainLabel(domain) {
      const labels = {
        'HEMATOLOGY': 'هماتولوژی',
        'PATHOLOGY': 'پاتولوژی',
        'CYTOPATHOLOGY': 'سیتوپاتولوژی',
        'URINALYSIS': 'آنالیز ادرار',
        'PARASITOLOGY': 'پارازیتولوژی',
        'CLINICAL_CHEMISTRY': 'شیمی بالینی',
        'OTHER': 'سایر'
      };
      return labels[domain] || domain;
    },

    getDomainColor(domain) {
      const colors = {
        'HEMATOLOGY': 'bg-red-100 text-red-700 dark:bg-red-900 dark:text-red-300',
        'PATHOLOGY': 'bg-purple-100 text-purple-700 dark:bg-purple-900 dark:text-purple-300',
        'CYTOPATHOLOGY': 'bg-pink-100 text-pink-700 dark:bg-pink-900 dark:text-pink-300',
        'URINALYSIS': 'bg-yellow-100 text-yellow-700 dark:bg-yellow-900 dark:text-yellow-300',
        'PARASITOLOGY': 'bg-green-100 text-green-700 dark:bg-green-900 dark:text-green-300',
        'CLINICAL_CHEMISTRY': 'bg-blue-100 text-blue-700 dark:bg-blue-900 dark:text-blue-300',
        'OTHER': 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300'
      };
      return colors[domain] || colors.OTHER;
    },

    getVerdictColor(verdict) {
      const colors = {
        'APPROVE': 'text-success',
        'REJECT': 'text-error',
        'CORRECT': 'text-warning',
        'PENDING': 'text-info'
      };
      return colors[verdict] || 'text-tertiary';
    },

    truncateText(text, length = 100) {
      if (!text) return '';
      return text.length > length ? text.slice(0, length) + '…' : text;
    }
  }));
});

/*
<!-- EADL Panel Template -->
<div x-data="eadlPanel()" class="eadl-panel" :class="{ 'open': $store.uiStore.eadlOpen }" x-transition>
  <!-- Header -->
  <div class="panel-header">
    <div style="display: flex; align-items: center; gap: 8px;">
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"></path>
        <polyline points="22 4 12 14.01 9 11.01"></polyline>
      </svg>
      <h3 class="panel-title">پنل EADL</h3>
      <template x-if="stats.pending > 0">
        <span class="badge" style="background: var(--color-warning);" x-text="stats.pending"></span>
      </template>
    </div>
    <button class="panel-close" @click="close()" aria-label="بستن پنل EADL">
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <line x1="18" y1="6" x2="6" y2="18"></line>
        <line x1="6" y1="6" x2="18" y2="18"></line>
      </svg>
    </button>
  </div>

  <!-- Content -->
  <div class="panel-content">
    <!-- Stats Bar -->
    <div style="display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-bottom: 16px; padding: 12px; background: var(--color-bg-tertiary); border-radius: var(--radius-md);">
      <div style="text-align: center;">
        <div style="font-size: 1.5rem; font-weight: 700; color: var(--color-warning);" x-text="stats.pending"></div>
        <div style="font-size: 0.7rem; color: var(--color-text-tertiary);">در انتظار</div>
      </div>
      <div style="text-align: center;">
        <div style="font-size: 1.5rem; font-weight: 700; color: var(--color-info);" x-text="stats.reviewed"></div>
        <div style="font-size: 0.7rem; color: var(--color-text-tertiary);">بررسی شده</div>
      </div>
      <div style="text-align: center;">
        <div style="font-size: 1.5rem; font-weight: 700; color: var(--color-success);" x-text="stats.consensus"></div>
        <div style="font-size: 0.7rem; color: var(--color-text-tertiary);">اجماع</div>
      </div>
    </div>

    <!-- Current Case Detail -->
    <template x-if="currentCase">
      <div class="eadl-case-detail" style="animation: slideUp var(--transition-normal) ease-out;">
        <div style="display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 16px;">
          <div>
            <span class="badge" :class="getDomainColor(currentCase.domain)" x-text="getDomainLabel(currentCase.domain)"></span>
            <span style="margin-right: 8px; font-size: 0.75rem; color: var(--color-text-tertiary);" x-text="formatDate(currentCase.created_at)"></span>
          </div>
          <button class="btn btn-ghost btn-sm" @click="closeCase()">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <line x1="18" y1="6" x2="6" y2="18"></line>
              <line x1="6" y1="6" x2="18" y2="18"></line>
            </svg>
            بستن
          </button>
        </div>

        <div style="margin-bottom: 16px;">
          <label style="font-size: 0.75rem; font-weight: 600; color: var(--color-text-tertiary); margin-bottom: 4px; display: block;">سوال کاربر</label>
          <p style="color: var(--color-text-primary);" x-text="currentCase.query"></p>
        </div>

        <div style="margin-bottom: 16px;">
          <label style="font-size: 0.75rem; font-weight: 600; color: var(--color-text-tertiary); margin-bottom: 4px; display: block;">پاسخ ربات</label>
          <div class="markdown-content" x-html="currentCase.response"></div>
        </div>

        <template x-if="currentCase.keywords?.length">
          <div style="margin-bottom: 16px; padding: 10px; background: var(--color-bg-tertiary); border-radius: var(--radius-md);">
            <div style="font-size: 0.75rem; font-weight: 600; color: var(--color-text-tertiary); margin-bottom: 6px;">کلیدواژه‌ها</div>
            <div style="display: flex; flex-wrap: wrap; gap: 6px;">
              <template x-for="kw in currentCase.keywords" :key="kw">
                <span style="font-size: 0.7rem; padding: 2px 8px; background: var(--color-bg-primary); border-radius: var(--radius-full);" x-text="kw"></span>
              </template>
            </div>
          </div>
        </template>

        <template x-if="currentCase.meta?.confidence_score">
          <div style="margin-bottom: 16px; padding: 10px; background: var(--color-primary-light); border-radius: var(--radius-md);">
            <div style="display: flex; justify-content: space-between; align-items: center; font-size: 0.8125rem;">
              <span>امتیاز اطمینان سیستم</span>
              <span style="font-weight: 700;" :class="getVerdictColor(currentCase.meta.confidence_score >= 0.8 ? 'APPROVE' : currentCase.meta.confidence_score >= 0.6 ? 'CORRECT' : 'REJECT')" x-text="Math.round(currentCase.meta.confidence_score * 100) + '%'"></span>
            </div>
          </div>
        </template>

        <!-- Action Buttons -->
        <div style="display: flex; gap: 8px; flex-wrap: wrap;">
          <button class="btn btn-success" @click="submitReview(currentCase.id, 'APPROVE')" :disabled="isLoading">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="inline-block ml-1">
              <polyline points="20 6 9 17 4 12"></polyline>
            </svg>
            تایید
          </button>
          <button class="btn btn-danger" @click="submitReview(currentCase.id, 'REJECT')" :disabled="isLoading">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="inline-block ml-1">
              <line x1="18" y1="6" x2="6" y2="18"></line>
              <line x1="6" y1="6" x2="18" y2="18"></line>
            </svg>
            رد
          </button>
          <button class="btn btn-warning" @click="showCorrectionModal = true" :disabled="isLoading">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="inline-block ml-1">
              <path d="M17 3a2.828 2.828 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5L17 3z"></path>
            </svg>
            اصلاح
          </button>
        </div>
      </div>
    </template>

    <!-- Pending Cases List -->
    <template x-if="!currentCase && userRole !== 'user'">
      <div class="eadl-cases-list">
        <template x-if="isLoading">
          <div style="display: flex; justify-content: center; padding: 40px;">
            <div class="loading-spinner" style="width: 32px; height: 32px; border: 3px solid var(--color-border-light); border-top-color: var(--color-primary); border-radius: 50%; animation: spin 1s linear infinite;"></div>
          </div>
        </template>

        <template x-if="!isLoading && pendingCases.length === 0">
          <div style="display: flex; flex-direction: column; align-items: center; justify-content: center; height: 100%; color: var(--color-text-muted); text-align: center; padding: 40px 20px;">
            <svg width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" style="opacity: 0.3; margin-bottom: 16px;">
              <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"></path>
              <polyline points="22 4 12 14.01 9 11.01"></polyline>
            </svg>
            <p style="font-size: 0.9375rem; margin-bottom: 8px;">هیچ کیس در انتظار بررسی وجود ندارد</p>
            <p style="font-size: 0.8125rem;">وقتی کاربران نیاز به نظر متخصص داشته باشند، اینجا نمایش داده می‌شود</p>
          </div>
        </template>

        <template x-if="!isLoading && pendingCases.length > 0">
          <div style="display: flex; flex-direction: column; gap: 8px;">
            <template x-for="caseItem in pendingCases" :key="caseItem.id">
              <button class="eadl-case" @click="viewCase(caseItem.id)" style="text-align: right; width: 100%; padding: 12px; background: var(--color-bg-primary); border: 1px solid var(--color-border-light); border-radius: var(--radius-md); transition: all var(--transition-fast);" :style="{ 'border-color': hover ? 'var(--color-primary)' : 'var(--color-border-light)', 'box-shadow': hover ? 'var(--shadow-md)' : 'none' }" @mouseenter="hover = true" @mouseleave="hover = false" x-data="{ hover: false }">
                <div class="eadl-case-header">
                  <span class="badge" :class="getDomainColor(caseItem.domain)" x-text="getDomainLabel(caseItem.domain)"></span>
                  <div class="eadl-case-meta">
                    <span x-text="formatDate(caseItem.created_at)"></span>
                    <template x-if="caseItem.meta?.confidence_score">
                      <span :class="getVerdictColor(caseItem.meta.confidence_score >= 0.8 ? 'APPROVE' : caseItem.meta.confidence_score >= 0.6 ? 'CORRECT' : 'REJECT')" x-text="Math.round(caseItem.meta.confidence_score * 100) + '%'"></span>
                    </template>
                  </div>
                </div>
                <p class="eadl-case-query" x-text="truncateText(caseItem.query, 120)"></p>
                <template x-if="caseItem.response">
                  <p class="eadl-case-response" x-text="truncateText(caseItem.response, 150)"></p>
                </template>
              </button>
            </template>
          </div>
        </template>
      </div>
    </template>

    <!-- Access Request for Non-Experts -->
    <template x-if="userRole === 'user'">
      <div style="display: flex; flex-direction: column; align-items: center; justify-content: center; height: 100%; color: var(--color-text-muted); text-align: center; padding: 40px 20px;">
        <svg width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" style="opacity: 0.3; margin-bottom: 16px;">
          <circle cx="12" cy="12" r="10"></circle>
          <path d="M12 6v6l4 2"></path>
        </svg>
        <h4 style="color: var(--color-text-secondary); margin-bottom: 8px;">پنل تخصصی EADL</h4>
        <p style="font-size: 0.875rem; margin-bottom: 16px; max-width: 280px;">این پنل مخصوص متخصصین و پزشکان برای بازبینی و اصلاح پاسخ‌های ربات است. اگر متخصص علوم آزمایشگاهی یا پزشک هستید، می‌توانید درخواست عضویت دهید.</p>
        <button class="btn btn-primary" @click="requestAccess()">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="inline-block ml-2">
            <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"></path>
            <circle cx="9" cy="7" r="4"></circle>
            <path d="M22 21v-2a4 4 0 0 0-3-3.87"></path>
            <path d="M16 3.13a4 4 0 0 1 0 7.75"></path>
          </svg>
          درخواست عضویت
        </button>
      </div>
    </template>
  </div>
</div>

<!-- Correction Modal -->
<div x-show="showCorrectionModal" x-transition class="modal-overlay" @click.self="showCorrectionModal = false">
  <div class="modal" style="max-width: 500px;">
    <div class="modal-header">
      <h3 class="modal-title">ثبت اصلاحیه</h3>
      <button class="modal-close" @click="showCorrectionModal = false">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <line x1="18" y1="6" x2="6" y2="18"></line>
          <line x1="6" y1="6" x2="18" y2="18"></line>
        </svg>
      </button>
    </div>
    <div class="modal-body">
      <textarea x-model="correctionText" placeholder="تشخیص صحیح یا نکته آموزشی خود را تایپ کنید..." style="width: 100%; min-height: 120px; padding: 12px; border: 1px solid var(--color-border-light); border-radius: var(--radius-md); font-family: inherit; resize: vertical;"></textarea>
    </div>
    <div class="modal-footer">
      <button class="btn btn-secondary" @click="showCorrectionModal = false">انصراف</button>
      <button class="btn btn-warning" @click="submitCorrection()" :disabled="isLoading || !correctionText.trim()">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="inline-block ml-1">
          <path d="M17 3a2.828 2.828 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5L17 3z"></path>
        </svg>
        ارسال اصلاحیه
      </button>
    </div>
  </div>
</div>

<style>
@keyframes spin {
  to { transform: rotate(360deg); }
}
@keyframes slideUp {
  from { opacity: 0; transform: translateY(10px); }
  to { opacity: 1; transform: translateY(0); }
}
</style>
*/