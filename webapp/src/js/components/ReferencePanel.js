/**
 * OLIGOBOT WebApp - Reference Panel Component
 * Displays citations and references for assistant messages
 */

document.addEventListener('alpine:init', () => {
  Alpine.data('referencePanel', () => ({
    currentMessageId: null,
    references: [],
    eadlMeta: null,

    init() {
      // Listen for reference requests
      window.addEventListener('references:open', () => this.open());
      window.addEventListener('references:close', () => this.close());
      window.addEventListener('references:scroll-to', (e) => this.scrollToMessage(e.detail.messageId));
      window.addEventListener('references:update', (e) => this.updateReferences(e.detail));
    },

    updateReferences({ messageId, references, eadlMeta }) {
      this.currentMessageId = messageId;
      this.references = references || [];
      this.eadlMeta = eadlMeta || null;
    },

    open() {
      this.$dispatch('ui:open-references');
    },

    close() {
      this.$dispatch('ui:close-references');
    },

    scrollToMessage(messageId) {
      this.currentMessageId = messageId;
      this.$nextTick(() => {
        const el = this.$refs[`ref-${messageId}`];
        if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
      });
    },

    get hasReferences() {
      return this.references.length > 0;
    },

    get hasEADL() {
      return this.eadlMeta && Object.keys(this.eadlMeta).length > 0;
    },

    formatSource(source) {
      if (!source) return 'منبع ناشناس';
      // Clean up source name
      return source
        .replace(/_/g, ' ')
        .replace(/\b\w/g, l => l.toUpperCase());
    },

    formatPage(page) {
      if (!page) return '';
      return `صفحه ${page}`;
    },

    getConfidenceColor(score) {
      if (score >= 0.8) return 'text-success';
      if (score >= 0.6) return 'text-warning';
      return 'text-error';
    },

    getConfidenceLabel(score) {
      if (score >= 0.8) return 'بالا';
      if (score >= 0.6) return 'متوسط';
      return 'پایین';
    },

    copyReference(ref) {
      const text = `منبع: ${ref.source}${ref.page ? `، صفحه ${ref.page}` : ''}\n${ref.content}`;
      navigator.clipboard.writeText(text);
      this.$dispatch('toast', { type: 'success', message: 'مرجع کپی شد' });
    },

    openSource(ref) {
      if (ref.url) {
        window.open(ref.url, '_blank', 'noopener,noreferrer');
      }
    }
  }));
});

/*
<div x-data="referencePanel()" class="references-panel" :class="{ 'open': $store.uiStore.referencesOpen }" x-transition>
  <!-- Header -->
  <div class="panel-header">
    <h3 class="panel-title">
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="inline-block ml-2">
        <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>
        <polyline points="14 2 14 8 20 8"></polyline>
        <line x1="16" y1="13" x2="8" y2="13"></line>
        <line x1="16" y1="17" x2="8" y2="17"></line>
      </svg>
      مراجع و منابع
      <template x-if="hasReferences">
        <span class="badge" x-text="references.length"></span>
      </template>
    </h3>
    <button class="panel-close" @click="close()" aria-label="بستن پنل مراجع">
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <line x1="18" y1="6" x2="6" y2="18"></line>
        <line x1="6" y1="6" x2="18" y2="18"></line>
      </svg>
    </button>
  </div>

  <!-- Content -->
  <div class="panel-content">
    <!-- EADL Meta -->
    <template x-if="hasEADL">
      <div class="eadl-summary" style="background: var(--color-primary-light); border: 1px solid var(--color-primary); border-radius: var(--radius-md); padding: 12px; margin-bottom: 16px;">
        <div style="display: flex; align-items: center; gap: 8px; margin-bottom: 8px;">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="color: var(--color-primary);">
            <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"></path>
            <polyline points="22 4 12 14.01 9 11.01"></polyline>
          </svg>
          <strong style="color: var(--color-primary);">ای‌د‌ال (EADL) - حافظه تجربی</strong>
        </div>
        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 8px; font-size: 0.8125rem;">
          <div>
            <span style="color: var(--color-text-tertiary);">وضعیت:</span>
            <span x-text="eadlMeta.status" style="font-weight: 600; text-transform: capitalize;"></span>
          </div>
          <div>
            <span style="color: var(--color-text-tertiary);">اطمینان:</span>
            <span :class="getConfidenceColor(eadlMeta.confidence_score)" x-text="getConfidenceLabel(eadlMeta.confidence_score)"></span>
            <span style="color: var(--color-text-tertiary);">(<span x-text="Math.round(eadlMeta.confidence_score * 100)"></span>%)</span>
          </div>
          <div style="grid-column: span 2;">
            <span style="color: var(--color-text-tertiary);">تعداد کیس‌های مشابه:</span>
            <span x-text="eadlMeta.total_cases || 0" style="font-weight: 600;"></span>
          </div>
        </div>
      </div>
    </template>

    <!-- References List -->
    <template x-if="hasReferences">
      <div class="references-list">
        <template x-for="ref in references" :key="ref.id || ref.index">
          <div class="reference-item" :ref="'ref-' + currentMessageId + '-' + ref.index">
            <div class="reference-header">
              <div class="reference-source">
                <span class="reference-source-icon">
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"></path>
                    <path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"></path>
                  </svg>
                </span>
                <span x-text="formatSource(ref.source)"></span>
              </div>
              <div class="reference-meta">
                <template x-if="ref.page">
                  <span>📄 <span x-text="formatPage(ref.page)"></span></span>
                </template>
                <template x-if="ref.score !== undefined">
                  <span :class="getConfidenceColor(ref.score)" x-text="getConfidenceLabel(ref.score) + ' (' + Math.round(ref.score * 100) + '%)'"></span>
                </template>
              </div>
            </div>

            <template x-if="ref.visual">
              <div class="reference-visual">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="inline-block ml-1" style="vertical-align: middle;">
                  <rect x="3" y="3" width="18" height="18" rx="2" ry="2"></rect>
                  <circle cx="8.5" cy="8.5" r="1.5"></circle>
                  <polyline points="21 15 16 10 5 21"></polyline>
                </svg>
                <span x-text="ref.visual"></span>
              </div>
            </template>

            <div class="reference-content" x-html="ref.content || ref.snippet || ''"></div>

            <div style="display: flex; gap: 8px; margin-top: 10px; padding-top: 10px; border-top: 1px solid var(--color-border-light);">
              <button class="btn btn-ghost btn-sm" @click="copyReference(ref)">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="inline-block ml-1">
                  <rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect>
                  <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path>
                </svg>
                کپی
              </button>
              <template x-if="ref.url">
                <button class="btn btn-ghost btn-sm" @click="openSource(ref)">
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="inline-block ml-1">
                    <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"></path>
                    <polyline points="15 3 21 3 21 9"></polyline>
                    <line x1="10" y1="14" x2="21" y2="3"></line>
                  </svg>
                  باز کردن منبع
                </button>
              </template>
            </div>
          </div>
        </template>
      </div>
    </template>

    <!-- Empty State -->
    <template x-if="!hasReferences && !hasEADL">
      <div style="display: flex; flex-direction: column; align-items: center; justify-content: center; height: 100%; color: var(--color-text-muted); text-align: center; padding: 40px 20px;">
        <svg width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" style="opacity: 0.3; margin-bottom: 16px;">
          <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>
          <polyline points="14 2 14 8 20 8"></polyline>
        </svg>
        <p style="font-size: 0.9375rem; margin-bottom: 8px;">مرجعی برای این پاسخ وجود ندارد</p>
        <p style="font-size: 0.8125rem;">منابع هنگام دریافت پاسخ از سرور نمایش داده می‌شوند</p>
      </div>
    </template>
  </div>
</div>
*/