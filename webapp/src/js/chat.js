/**
 * OLIGOBOT WebApp - Chat Logic
 * Main chat functionality: sending messages, streaming, history management
 */

import { api } from './api.js';
import { formatRelativeJalali } from './utils/date.js';
import { uid } from './utils/helpers.js';

// ==========================================
// Alpine Component
// ==========================================

document.addEventListener('alpine:init', () => {
  Alpine.data('chat', () => ({
    // State
    inputValue: '',
    isComposing: false,
    showSuggestions: true,
    showScrollButton: false,
    suggestedQueries: [
      'رنج نرمال هموگلوبین در مردان و زنان چقدر است؟',
      'تفسیر آزمایش CBC و اندیکس‌های گلبولی (MCV, MCH, MCHC)',
      'علائم و تشخیص آزمایشگاهی کم‌خونی فقر آهن',
      'روش رنگ‌آمیزی گیمسا در لام خون محیطی',
      'تفاوت کست‌های ادراری هیالین و گرانولار چیست؟'
    ],

    // Refs
    messageInput: null,
    messagesContainer: null,

    init() {
      this.messageInput = this.$refs.messageInput;
      this.messagesContainer = this.$refs.messagesContainer;

      // Listen for events
      window.addEventListener('chat:send', () => this.sendMessage());
      window.addEventListener('chat:focus-input', () => this.focusInput());
      window.addEventListener('chat:retry', (e) => this.retryMessage(e.detail.messageId));
      window.addEventListener('chat:delete', (e) => this.deleteMessage(e.detail.messageId));

      // Auto-scroll when messages change
      this.$watch('$store.chatStore.messages.length', () => {
        if (this.$store.userStore?.preferences?.autoScroll !== false) {
          this.scrollToBottom();
        }
      });

      // Focus input on load
      this.$nextTick(() => this.focusInput());
    },

    // ==========================================
    // Input Handling
    // ==========================================

    handleInput(event) {
      this.inputValue = event.target.value;
      this.updateTextareaHeight();
    },

    handleKeydown(event) {
      if (event.key === 'Enter' && !event.shiftKey && (event.ctrlKey || event.metaKey)) {
        event.preventDefault();
        this.sendMessage();
      } else if (event.key === 'Enter' && !event.shiftKey && !event.ctrlKey && !event.metaKey) {
        // Regular Enter - send message
        event.preventDefault();
        this.sendMessage();
      }
    },

    handleCompositionStart() {
      this.isComposing = true;
    },

    handleCompositionEnd(event) {
      this.isComposing = false;
      this.inputValue = event.target.value;
      this.updateTextareaHeight();
    },

    updateTextareaHeight() {
      if (!this.messageInput) return;
      this.messageInput.style.height = 'auto';
      const height = Math.min(this.messageInput.scrollHeight, 160);
      this.messageInput.style.height = height + 'px';
    },

    focusInput() {
      this.$nextTick(() => {
        if (this.messageInput) {
          this.messageInput.focus();
        }
      });
    },

    // ==========================================
    // Send Message
    // ==========================================

    async sendMessage(overrideText = null) {
      const content = (overrideText ?? this.inputValue).trim();
      if (!content || this.$store.chatStore.isStreaming) return;

      // Clear input
      if (overrideText === null) {
        this.inputValue = '';
        this.updateTextareaHeight();
      }
      this.showSuggestions = false;

      // Add user message
      this.$store.chatStore.addUserMessage(content, {
        hasImage: false,
        hasFile: false
      });

      // Start streaming placeholder
      const assistantMsg = this.$store.chatStore.startStreaming({
        intent: '',
        domain: ''
      });

      // Scroll to bottom
      this.scrollToBottom();

      try {
        // Get conversation history for context
        const context = this.$store.chatStore.getMessagesForAPI(10);

        // Get user preferences
        const showReferences = this.$store.userStore.preferences.showReferences;
        const careerContext = this.$store.userStore.career || this.$store.userStore.careerConfig?.id;
        const language = this.$store.userStore.preferences.language || 'fa';

        // Start streaming
        const streamUrl = await api.sendQueryStream(content, {
          context,
          showReferences,
          careerContext,
          language
        });

        // Initialize streaming
        this.initStreaming(streamUrl, assistantMsg.id);

      } catch (err) {
        console.error('Failed to send message:', err);
        this.$store.chatStore.errorStreaming(err.message || 'خطا در ارسال پیام');
        this.$dispatch('toast', { type: 'error', message: 'ارسال پیام ناموفق بود' });
      }
    },

    stopStreaming() {
      window.dispatchEvent(new CustomEvent('chat:stop-stream'));
      this.$store.chatStore.completeStreaming({});
    },

    // ==========================================
    // Streaming
    // ==========================================

    initStreaming(streamUrl, messageId) {
      const authHeaders = window.auth?.getAuthHeaders ? window.auth.getAuthHeaders() : {};
      window.dispatchEvent(new CustomEvent('chat:start-stream', {
        detail: {
          url: streamUrl,
          messageId,
          headers: authHeaders,
          onMessage: (chunk, fullContent, meta) => {
            if (chunk) {
              this.$store.chatStore.appendStreamingChunk(chunk);
              if (this.$store.userStore?.preferences?.autoScroll !== false) {
                this.scrollToBottom();
              }
            }
            if (meta) {
              this.$store.chatStore.updateMessageMeta(messageId, meta);
            }
          },
          onComplete: (result) => {
            this.$store.chatStore.completeStreaming({
              references: result.references || [],
              eadlMeta: result.eadlMeta || null,
              usage: result.usage || null
            });

            // Update references panel
            window.dispatchEvent(new CustomEvent('references:update', {
              detail: {
                messageId,
                references: result.references || [],
                eadlMeta: result.eadlMeta || null
              }
            }));

            // Update EADL panel if needed
            if (result.eadlMeta) {
              window.dispatchEvent(new CustomEvent('eadl:update', { detail: result.eadlMeta }));
            }

            // Refresh quota
            this.$store.userStore?.refreshSubscription?.();
          },
          onError: (error) => {
            this.$store.chatStore.errorStreaming(error.message || 'خطا در دریافت پاسخ');
            this.$dispatch('toast', { type: 'error', message: error.message || 'خطا در دریافت پاسخ' });
          }
        }
      }));
    },

    // ==========================================
    // Message Actions
    // ==========================================

    retryMessage(messageId) {
      const messages = this.$store.chatStore.messages;
      const idx = messages.findIndex(m => m.id === messageId);
      if (idx === -1) return;

      const target = messages[idx];
      let userText = null;
      if (target.type === 'error' && idx > 0 && messages[idx - 1].type === 'user') {
        userText = messages[idx - 1].content;
        this.$store.chatStore.deleteMessage(target.id);
      } else if (target.type === 'user') {
        userText = target.content;
      }

      if (userText) {
        this.sendMessage(userText);
      }
    },

    deleteMessage(messageId) {
      this.$store.chatStore.deleteMessage(messageId);
    },

    // ==========================================
    // Suggestions
    // ==========================================

    useSuggestion(query) {
      this.inputValue = query;
      this.showSuggestions = false;
      this.$nextTick(() => this.sendMessage());
    },

    // ==========================================
    // Scroll
    // ==========================================

    handleScroll() {
      if (!this.messagesContainer) return;
      const { scrollTop, scrollHeight, clientHeight } = this.messagesContainer;
      this.showScrollButton = (scrollHeight - scrollTop - clientHeight) > 160;
    },

    scrollToBottom() {
      this.$nextTick(() => {
        if (this.messagesContainer) {
          this.messagesContainer.scrollTop = this.messagesContainer.scrollHeight;
          this.showScrollButton = false;
        }
      });
    }
  }));
});

/*
<!-- Chat Template (for reference) -->
<div x-data="chat()" class="chat-messages" x-ref="messagesContainer" role="log" aria-live="polite" aria-label="پیام‌های چت">
  <!-- Messages -->
  <template x-for="message in $store.chatStore.messages" :key="message.id">
    <div x-data="messageComponent(message)" class="message" :class="{ 'user': message.type === 'user', 'assistant': message.type === 'assistant', 'streaming': message.status === 'streaming', 'error': message.type === 'error' }" x-transition:enter="transition ease-out duration-300" x-transition:enter-start="opacity-0 translate-y-2" x-transition:enter-end="opacity-100 translate-y-0">
      <div class="message-avatar" :aria-label="message.type === 'user' ? 'شما' : 'OLIGOBOT'" x-text="message.type === 'user' ? '👤' : (message.type === 'error' ? '⚠️' : '🤖')"></div>

      <div class="message-content">
        <div :class="['message-bubble', message.type === 'user' ? 'user-bubble' : (message.type === 'error' ? 'error-bubble' : 'assistant-bubble')]" x-html="messageComponent(message).renderContent()"></div>

        <div class="message-meta">
          <span x-text="formatRelativeJalali(message.timestamp)"></span>
          <template x-if="message.meta?.references?.length > 0">
            <button class="action-btn" @click="$dispatch('references:scroll-to', { messageId: message.id })" title="مشاهده مراجع">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>
                <polyline points="14 2 14 8 20 8"></polyline>
                <line x1="16" y1="13" x2="8" y2="13"></line>
                <line x1="16" y1="17" x2="8" y2="17"></line>
              </svg>
            </button>
          </template>

          <div class="message-actions" x-show="messageComponent(message).showActions" x-transition>
            <button class="action-btn" @click="messageComponent(message).copyMessage()" :title="messageComponent(message).copied ? 'کپی شد' : 'کپی متن'">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" x-show="!messageComponent(message).copied">
                <rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect>
                <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path>
              </svg>
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" x-show="messageComponent(message).copied">
                <polyline points="20 6 9 17 4 12"></polyline>
              </svg>
            </button>

            <template x-if="message.type === 'error'">
              <button class="action-btn" @click="$dispatch('chat:retry', { messageId: message.id })" title="تلاش مجدد">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <polyline points="1 4 1 10 7 10"></polyline>
                  <path d="M3.51 15a9 9 0 1 0 2.13-9.36L1 10"></path>
                </svg>
              </button>
            </template>

            <button class="action-btn" @click="messageComponent(message).shareMessage()" title="اشتراک‌گذاری">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <circle cx="18" cy="5" r="3"></circle>
                <circle cx="6" cy="12" r="3"></circle>
                <circle cx="18" cy="19" r="3"></circle>
                <line x1="8.59" y1="13.51" x2="15.42" y2="17.49"></line>
                <line x1="15.41" y1="6.51" x2="8.59" y2="10.49"></line>
              </svg>
            </button>

            <button class="action-btn" @click="messageComponent(message).deleteMessage()" title="حذف" style="color: var(--color-error);">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <polyline points="3 6 5 6 21 6"></polyline>
                <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path>
              </svg>
            </button>
          </div>
        </div>
      </div>
    </div>
  </template>

  <!-- Typing Indicator -->
  <template x-if="$store.chatStore.isStreaming">
    <div class="message assistant">
      <div class="message-avatar">🤖</div>
      <div class="message-content">
        <div class="message-bubble assistant-bubble">
          <div class="typing-indicator">
            <span></span><span></span><span></span>
          </div>
        </div>
      </div>
    </div>
  </template>

  <!-- Suggestions -->
  <template x-if="showSuggestions && inputValue.length === 0 && $store.chatStore.messages.length === 0">
    <div style="padding: 16px; display: flex; flex-direction: column; gap: 8px;">
      <p style="font-size: 0.75rem; color: var(--color-text-tertiary); font-weight: 500;">پیشنهادات:</p>
      <template x-for="suggestion in suggestedQueries" :key="suggestion">
        <button class="btn btn-ghost btn-sm" @click="useSuggestion(suggestion)" style="justify-content: flex-start; text-align: right;" x-text="suggestion"></button>
      </template>
    </div>
  </template>

  <!-- Scroll to bottom button -->
  <button class="scroll-to-bottom" style="position: absolute; bottom: 80px; left: 16px; width: 40px; height: 40px; border-radius: 50%; background: var(--color-primary); color: white; border: none; box-shadow: var(--shadow-lg); display: flex; align-items: center; justify-content: center; cursor: pointer; opacity: 0; visibility: hidden; transition: all var(--transition-fast); z-index: 10;" @click="scrollToBottom()" x-show="showScrollButton" x-transition:enter="transition ease-out duration-200" x-transition:enter-start="opacity-0 scale-90" x-transition:enter-end="opacity-100 scale-100" x-transition:leave="transition ease-in duration-200" x-transition:leave-start="opacity-100 scale-100" x-transition:leave-end="opacity-0 scale-90">
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
      <polyline points="6 9 12 15 18 9"></polyline>
    </svg>
  </button>
</div>

<!-- Input Area -->
<div class="chat-input-area">
  <div class="input-wrapper">
    <div class="input-actions">
      <button type="button" class="input-btn" @click="$dispatch('image-upload:open')" title="تصویر" aria-label="آپلود تصویر">
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <rect x="3" y="3" width="18" height="18" rx="2" ry="2"></rect>
          <circle cx="8.5" cy="8.5" r="1.5"></circle>
          <polyline points="21 15 16 10 5 21"></polyline>
        </svg>
      </button>
      <button type="button" class="input-btn" @click="$dispatch('file-upload:open')" title="فایل" aria-label="آپلود فایل">
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>
          <polyline points="14 2 14 8 20 8"></polyline>
        </svg>
      </button>
    </div>
    <textarea
      x-ref="messageInput"
      id="message-input"
      placeholder="سوال آزمایشگاهی خود را بپرسید..."
      @input="handleInput($event)"
      @keydown="handleKeydown($event)"
      @compositionstart="handleCompositionStart()"
      @compositionend="handleCompositionEnd($event)"
      x-model="inputValue"
      rows="1"
      aria-label="متن پیام"
    ></textarea>
    <button type="button" class="send-btn" @click="sendMessage()" :disabled="!inputValue.trim() || $store.chatStore.isStreaming" aria-label="ارسال پیام">
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <line x1="22" y1="2" x2="11" y2="13"></line>
        <polygon points="22 2 15 22 11 13 2 9 22 2"></polygon>
      </svg>
    </button>
  </div>
  <div class="input-hint">
    <kbd>Enter</kbd> ارسال • <kbd>Shift</kbd>+<kbd>Enter</kbd> خط جدید • <kbd>Ctrl</kbd>+<kbd>Enter</kbd> ارسال
  </div>
</div>

<!-- Streaming Response Component -->
<div x-data="streamingResponse()" x-ref="streamingResponse"></div>
*/