/**
 * OLIGOBOT WebApp - Message Component
 * Renders chat messages with markdown, streaming, actions
 */

// ==========================================
// Alpine Component
// ==========================================

document.addEventListener('alpine:init', () => {
  Alpine.data('messageComponent', (message) => ({
    message,
    showActions: false,
    isExpanded: false,
    copied: false,

    init() {
      // Enhance rendered markdown after Alpine updates DOM
      this.$nextTick(() => {
        if (window.markdown) {
          window.markdown.enhanceRenderedContent(this.$el);
        }
      });
    },

    get isUser() {
      return this.message.type === 'user';
    },

    get isAssistant() {
      return this.message.type === 'assistant';
    },

    get isStreaming() {
      return this.message.status === 'streaming';
    },

    get isError() {
      return this.message.type === 'error';
    },

    get formattedTime() {
      if (!this.message.timestamp) return '';
      const date = new Date(this.message.timestamp);
      return date.toLocaleTimeString('fa-IR', { hour: '2-digit', minute: '2-digit' });
    },

    get formattedDate() {
      if (!this.message.timestamp) return '';
      const date = new Date(this.message.timestamp);
      return date.toLocaleDateString('fa-IR', { weekday: 'short', day: 'numeric', month: 'short' });
    },

    get hasReferences() {
      return this.message.meta?.references?.length > 0;
    },

    get hasEADLMeta() {
      return this.message.meta?.eadlMeta && Object.keys(this.message.meta.eadlMeta).length > 0;
    },

    get avatarIcon() {
      if (this.isUser) return '👤';
      if (this.isError) return '⚠️';
      return '🤖';
    },

    get bubbleClasses() {
      const base = 'message-bubble';
      if (this.isUser) return `${base} user-bubble`;
      if (this.isError) return `${base} error-bubble`;
      return `${base} assistant-bubble`;
    },

    get statusIcon() {
      switch (this.message.status) {
        case 'sending': return '⏳';
        case 'streaming': return '🔄';
        case 'complete': return '✓';
        case 'error': return '✗';
        default: return '';
      }
    },

    toggleActions() {
      this.showActions = !this.showActions;
    },

    async copyMessage() {
      try {
        await navigator.clipboard.writeText(this.message.content);
        this.copied = true;
        this.$dispatch('toast', { type: 'success', message: 'پیام کپی شد' });
        setTimeout(() => this.copied = false, 2000);
      } catch {
        this.$dispatch('toast', { type: 'error', message: 'کپی ناموفق بود' });
      }
    },

    retryMessage() {
      if (this.isError) {
        this.$dispatch('chat:retry', { messageId: this.message.id });
      }
    },

    deleteMessage() {
      if (confirm('آیا از حذف این پیام اطمینان دارید؟')) {
        this.$dispatch('chat:delete', { messageId: this.message.id });
      }
    },

    shareMessage() {
      if (navigator.share) {
        navigator.share({
          title: 'OLIGOBOT Response',
          text: this.message.content
        });
      } else {
        this.copyMessage();
      }
    },

    toggleFavorite() {
      const isFav = this.$store.chatStore.toggleFavorite(this.message.id);
      this.$dispatch('toast', {
        type: 'info',
        message: isFav ? 'به علاقه‌مندی‌ها اضافه شد' : 'از علاقه‌مندی‌ها حذف شد'
      });
    },

    scrollToReferences() {
      if (this.hasReferences) {
        window.dispatchEvent(new CustomEvent('references:update', {
          detail: {
            messageId: this.message.id,
            references: this.message.meta?.references || [],
            eadlMeta: this.message.meta?.eadlMeta || null
          }
        }));
        this.$dispatch('references:open');
        this.$dispatch('references:scroll-to', { messageId: this.message.id });
      }
    },

    renderContent() {
      const content = this.message.content || '';
      if (!window.marked) return content;

      if (this.isStreaming) {
        const html = window.marked.parse(content);
        const safe = window.DOMPurify ? window.DOMPurify.sanitize(html) : html;
        return safe + '<span class="streaming-cursor"></span>';
      }

      if (window.markdown?.render) {
        return window.markdown.render(content);
      }
      const html = window.marked.parse(content);
      return window.DOMPurify ? window.DOMPurify.sanitize(html) : html;
    }
  }));
});

// ==========================================
// Template (for reference)
// ==========================================

/*
<div x-data="messageComponent(message)" class="message" :class="{ 'user': isUser, 'assistant': !isUser, 'streaming': isStreaming, 'error': isError }" x-transition:enter="transition ease-out duration-300" x-transition:enter-start="opacity-0 translate-y-2" x-transition:enter-end="opacity-100 translate-y-0">
  <div class="message-avatar" :aria-label="isUser ? 'شما' : 'OLIGOBOT'" x-text="avatarIcon"></div>

  <div class="message-content">
    <div :class="bubbleClasses" x-html="renderContent()"></div>

    <div class="message-meta">
      <span x-text="formattedTime"></span>
      <span>·</span>
      <span x-text="formattedDate"></span>

      <template x-if="hasReferences">
        <button class="action-btn" @click="scrollToReferences" title="مشاهده مراجع">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>
            <polyline points="14 2 14 8 20 8"></polyline>
            <line x1="16" y1="13" x2="8" y2="13"></line>
            <line x1="16" y1="17" x2="8" y2="17"></line>
            <polyline points="10 9 9 9 8 9"></polyline>
          </svg>
        </button>
      </template>

      <template x-if="hasEADLMeta">
        <button class="action-btn" @click="$dispatch('eadl:open')" title="اطلاعات EADL">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"></path>
            <polyline points="22 4 12 14.01 9 11.01"></polyline>
          </svg>
        </button>
      </template>

      <div class="message-actions" x-show="showActions" x-transition>
        <button class="action-btn" @click="copyMessage" :title="copied ? 'کپی شد' : 'کپی متن'">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" x-show="!copied">
            <rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect>
            <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path>
          </svg>
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" x-show="copied">
            <polyline points="20 6 9 17 4 12"></polyline>
          </svg>
        </button>

        <template x-if="isError">
          <button class="action-btn" @click="retryMessage" title="تلاش مجدد">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <polyline points="1 4 1 10 7 10"></polyline>
              <path d="M3.51 15a9 9 0 1 0 2.13-9.36L1 10"></path>
            </svg>
          </button>
        </template>

        <button class="action-btn" @click="shareMessage" title="اشتراک‌گذاری">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <circle cx="18" cy="5" r="3"></circle>
            <circle cx="6" cy="12" r="3"></circle>
            <circle cx="18" cy="19" r="3"></circle>
            <line x1="8.59" y1="13.51" x2="15.42" y2="17.49"></line>
            <line x1="15.41" y1="6.51" x2="8.59" y2="10.49"></line>
          </svg>
        </button>

        <button class="action-btn" @click="deleteMessage" title="حذف" style="color: var(--color-error);">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <polyline points="3 6 5 6 21 6"></polyline>
            <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path>
          </svg>
        </button>
      </div>
    </div>
  </div>
</div>
*/