/**
 * OLIGOBOT WebApp - Chat Store
 * Manages chat messages, streaming state, and message history
 */

// ==========================================
// Message Types
// ==========================================

const MESSAGE_TYPES = {
  USER: 'user',
  ASSISTANT: 'assistant',
  SYSTEM: 'system',
  ERROR: 'error'
};

const MESSAGE_STATUS = {
  SENDING: 'sending',
  SENT: 'sent',
  STREAMING: 'streaming',
  COMPLETE: 'complete',
  ERROR: 'error'
};

// ==========================================
// Chat Store (Alpine.js store)
// ==========================================

document.addEventListener('alpine:init', () => {
  Alpine.store('chatStore', {
    // State
    messages: [],
    currentStreamingMessage: null,
    isStreaming: false,
    abortController: null,
    pendingUserMessage: null,

    // Computed
    get lastMessage() {
      return this.messages[this.messages.length - 1] || null;
    },

    get lastAssistantMessage() {
      return [...this.messages].reverse().find(m => m.type === MESSAGE_TYPES.ASSISTANT) || null;
    },

    get messageCount() {
      return this.messages.length;
    },

    get favorites() {
      return this.messages.filter(m => m.isFavorite);
    },

    // Actions
    init() {
      this.loadFromStorage();
      this.setupEventListeners();
    },

    setupEventListeners() {
      // Listen for new messages from other tabs
      window.addEventListener('storage', (e) => {
        if (e.key === 'oligobot_chat_messages') {
          this.loadFromStorage();
        }
      });
    },

    loadFromStorage() {
      try {
        const stored = localStorage.getItem('oligobot_chat_messages');
        if (stored) {
          this.messages = JSON.parse(stored);
        }
      } catch (e) {
        console.error('Failed to load chat messages:', e);
        this.messages = [];
      }
    },

    saveToStorage() {
      try {
        // Keep only last 100 messages
        const toSave = this.messages.slice(-100);
        localStorage.setItem('oligobot_chat_messages', JSON.stringify(toSave));
      } catch (e) {
        console.error('Failed to save chat messages:', e);
      }
    },

    /**
     * Add a user message
     * @param {string} content
     * @param {Object} [meta]
     * @returns {Object} The created message
     */
    addUserMessage(content, meta = {}) {
      const message = {
        id: 'msg-' + Date.now() + '-' + Math.random().toString(36).slice(2, 7),
        type: MESSAGE_TYPES.USER,
        content,
        timestamp: Date.now(),
        status: MESSAGE_STATUS.SENT,
        meta: {
          hasImage: false,
          hasFile: false,
          ...meta
        }
      };
      this.messages.push(message);
      this.saveToStorage();
      return message;
    },

    /**
     * Start assistant streaming response
     * @param {Object} [options]
     * @returns {Object} The streaming message
     */
    startStreaming(options = {}) {
      const message = {
        id: 'msg-' + Date.now() + '-' + Math.random().toString(36).slice(2, 7),
        type: MESSAGE_TYPES.ASSISTANT,
        content: '',
        timestamp: Date.now(),
        status: MESSAGE_STATUS.STREAMING,
        meta: {
          references: [],
          eadlMeta: {},
          intent: '',
          domain: '',
          ...options
        }
      };
      this.messages.push(message);
      this.currentStreamingMessage = message;
      this.isStreaming = true;
      this.saveToStorage();
      return message;
    },

    /**
     * Append chunk to streaming message
     * @param {string} chunk
     */
    appendStreamingChunk(chunk) {
      if (this.currentStreamingMessage) {
        this.currentStreamingMessage.content += chunk;
        this.saveToStorage();
      }
    },

    /**
     * Complete streaming message
     * @param {Object} [finalMeta]
     */
    completeStreaming(finalMeta = {}) {
      if (this.currentStreamingMessage) {
        this.currentStreamingMessage.status = MESSAGE_STATUS.COMPLETE;
        this.currentStreamingMessage.meta = {
          ...this.currentStreamingMessage.meta,
          ...finalMeta
        };
        this.currentStreamingMessage = null;
        this.isStreaming = false;
        this.saveToStorage();
      }
    },

    /**
     * Error in streaming
     * @param {string} errorMessage
     */
    errorStreaming(errorMessage) {
      if (this.currentStreamingMessage) {
        this.currentStreamingMessage.content = errorMessage;
        this.currentStreamingMessage.status = MESSAGE_STATUS.ERROR;
        this.currentStreamingMessage.type = MESSAGE_TYPES.ERROR;
        this.currentStreamingMessage = null;
        this.isStreaming = false;
        this.saveToStorage();
      }
    },

    addAssistantMessage(content, meta = {}) {
      const message = {
        id: 'msg-' + Date.now() + '-' + Math.random().toString(36).slice(2, 7),
        type: MESSAGE_TYPES.ASSISTANT,
        content,
        timestamp: Date.now(),
        status: MESSAGE_STATUS.COMPLETE,
        isFavorite: false,
        meta: {
          references: [],
          eadlMeta: {},
          ...meta
        }
      };
      this.messages.push(message);
      this.saveToStorage();
      return message;
    },

    toggleFavorite(messageId) {
      const message = this.messages.find(m => m.id === messageId);
      if (message) {
        message.isFavorite = !message.isFavorite;
        this.saveToStorage();
        return message.isFavorite;
      }
      return false;
    },

    /**
     * Add system message
     * @param {string} content
     * @param {Object} [meta]
     */
    addSystemMessage(content, meta = {}) {
      const message = {
        id: 'msg-' + Date.now() + '-' + Math.random().toString(36).slice(2, 7),
        type: MESSAGE_TYPES.SYSTEM,
        content,
        timestamp: Date.now(),
        status: MESSAGE_STATUS.COMPLETE,
        meta
      };
      this.messages.push(message);
      this.saveToStorage();
      return message;
    },

    /**
     * Update message metadata (references, EADL, etc.)
     * @param {string} messageId
     * @param {Object} meta
     */
    updateMessageMeta(messageId, meta) {
      const message = this.messages.find(m => m.id === messageId);
      if (message) {
        message.meta = { ...message.meta, ...meta };
        this.saveToStorage();
      }
    },

    /**
     * Delete a message
     * @param {string} messageId
     */
    deleteMessage(messageId) {
      const index = this.messages.findIndex(m => m.id === messageId);
      if (index !== -1) {
        this.messages.splice(index, 1);
        this.saveToStorage();
      }
    },

    /**
     * Clear all messages
     */
    clearMessages() {
      this.messages = [];
      this.currentStreamingMessage = null;
      this.isStreaming = false;
      this.saveToStorage();
    },

    /**
     * Set pending user message (for optimistic UI)
     * @param {string} content
     */
    setPendingMessage(content) {
      this.pendingUserMessage = content;
    },

    /**
     * Clear pending message
     */
    clearPendingMessage() {
      this.pendingUserMessage = null;
    },

    /**
     * Retry failed message
     * @param {string} messageId
     */
    retryMessage(messageId) {
      const message = this.messages.find(m => m.id === messageId);
      if (message && message.status === MESSAGE_STATUS.ERROR) {
        message.status = MESSAGE_STATUS.SENDING;
        this.saveToStorage();
        // Trigger retry via event
        window.dispatchEvent(new CustomEvent('chat:retry', { detail: { messageId } }));
      }
    },

    /**
     * Get messages for API (formatted for backend)
     * @param {number} limit
     * @returns {Array}
     */
    getMessagesForAPI(limit = 10) {
      return this.messages
        .filter(m => m.type === MESSAGE_TYPES.USER || m.type === MESSAGE_TYPES.ASSISTANT)
        .slice(-limit)
        .map(m => ({
          role: m.type === MESSAGE_TYPES.USER ? 'user' : 'assistant',
          content: m.content
        }));
    },

    /**
     * Export chat history
     * @returns {string} JSON string
     */
    exportChat() {
      return JSON.stringify(this.messages, null, 2);
    },

    /**
     * Import chat history
     * @param {string} jsonString
     */
    importChat(jsonString) {
      try {
        const messages = JSON.parse(jsonString);
        if (Array.isArray(messages)) {
          this.messages = messages;
          this.saveToStorage();
        }
      } catch (e) {
        console.error('Failed to import chat:', e);
      }
    }
  });
});

// ==========================================
// Helper Functions
// ==========================================

function generateId(prefix = 'msg') {
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
}

// Export for non-Alpine usage
export { MESSAGE_TYPES, MESSAGE_STATUS };