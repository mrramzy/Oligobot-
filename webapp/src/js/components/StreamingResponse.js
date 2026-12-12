/**
 * OLIGOBOT WebApp - Streaming Response Component
 * Handles Server-Sent Events (SSE) for real-time token streaming
 */

document.addEventListener('alpine:init', () => {
  Alpine.data('streamingResponse', () => ({
    // State
    abortController: null,
    isConnected: false,
    isCompleted: false,
    buffer: '',
    messageId: null,

    // Configuration
    reconnectAttempts: 0,
    maxReconnectAttempts: 3,
    reconnectDelay: 1000,

    // Event handlers
    onMessage: null,
    onComplete: null,
    onError: null,

    init() {
      // Listen for stream start events
      window.addEventListener('chat:start-stream', (e) => this.startStream(e.detail));
      window.addEventListener('chat:stop-stream', () => this.stopStream());
    },

    /**
     * Start SSE stream
     * @param {Object} options
     * @param {string} options.url - SSE endpoint
     * @param {string} options.messageId - Message ID to update
     * @param {Function} options.onMessage - Callback for each chunk
     * @param {Function} options.onComplete - Callback on completion
     * @param {Function} options.onError - Callback on error
     */
    async startStream({ url, messageId, onMessage, onComplete, onError, headers = {} }) {
      this.stopStream(); // Stop any existing stream

      this.messageId = messageId;
      this.buffer = '';
      this.isCompleted = false;
      this.onMessage = onMessage;
      this.onComplete = onComplete;
      this.onError = onError;
      this.reconnectAttempts = 0;

      // The JWT travels in the Authorization header (never in the URL, so it
      // does not end up in access logs / browser history). AbortController
      // replaces EventSource's close() for cancellation.
      const controller = new AbortController();
      this.abortController = controller;

      try {
        const response = await fetch(url, {
          method: 'GET',
          headers: { ...headers, 'Accept': 'text/event-stream' },
          credentials: 'same-origin',
          signal: controller.signal
        });

        if (!response.ok) {
          this.handleError(new Error(`خطا در دریافت پاسخ (${response.status})`));
          return;
        }

        this.isConnected = true;
        this.reconnectAttempts = 0;

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let sseBuffer = '';

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          if (controller.signal.aborted) return;
          sseBuffer += decoder.decode(value, { stream: true });

          let sep;
          while ((sep = sseBuffer.indexOf('\n\n')) !== -1) {
            const rawEvent = sseBuffer.slice(0, sep);
            sseBuffer = sseBuffer.slice(sep + 2);
            this.handleSseEvent(rawEvent);
            if (this.isCompleted) return;
          }
        }

        if (!this.isCompleted) {
          this.handleError(new Error('اتصال استریم به پایان رسید'));
        }
      } catch (err) {
        if (controller.signal.aborted) return;
        this.handleError(err);
      }
    },

    handleSseEvent(rawEvent) {
      const dataLine = rawEvent.split('\n').find((l) => l.startsWith('data:'));
      if (!dataLine) return;
      const payload = dataLine.slice(5).trim();
      let data;
      try {
        data = JSON.parse(payload);
      } catch (e) {
        this.buffer += payload;
        if (this.onMessage) this.onMessage(payload, this.buffer);
        return;
      }

      switch (data.type) {
        case 'token':
          this.buffer += data.content || '';
          if (this.onMessage) this.onMessage(data.content || '', this.buffer);
          break;
        case 'complete':
          this.isCompleted = true;
          this.handleComplete(data);
          break;
        case 'error':
          this.isCompleted = true;
          this.handleError(new Error(data.message || data.content || 'خطا در استریم'));
          break;
        case 'metadata':
          if (this.onMessage) this.onMessage('', '', data.meta);
          break;
      }
    },

    handleComplete(data) {
      const finalContent = this.buffer || data.content || data.meta?.content || '';
      const onCompleteCb = this.onComplete;
      this.abortController = null;
      this.isConnected = false;
      this.cleanup();

      if (onCompleteCb) {
        onCompleteCb({
          content: finalContent,
          references: data.references || data.meta?.references || [],
          eadlMeta: data.eadl_meta || data.meta?.eadl_meta || null,
          usage: data.usage || data.meta?.usage || null
        });
      }
    },

    handleError(error) {
      const onErrorCb = this.onError;
      this.abortController = null;
      this.isConnected = false;
      this.cleanup();

      if (onErrorCb) {
        onErrorCb(error);
      }
    },

    stopStream() {
      if (this.abortController) {
        this.abortController.abort();
        this.abortController = null;
      }
      this.isConnected = false;
      this.cleanup();
    },

    cleanup() {
      this.abortController = null;
      this.buffer = '';
      this.onMessage = null;
      this.onComplete = null;
      this.onError = null;
    },

    destroy() {
      this.stopStream();
    }
  }));
});

/*
<!-- Usage in chat component -->
<script>
  // In chat.js, you would use it like:

  async sendMessage(content, options = {}) {
    // 1. Add user message
    const userMsg = this.chatStore.addUserMessage(content, options.meta);

    // 2. Start streaming placeholder
    const assistantMsg = this.chatStore.startStreaming({
      intent: options.intent,
      domain: options.domain
    });

    // 3. Initialize stream
    this.streamingResponse.startStream({
      url: '/api/v1/query/stream',
      messageId: assistantMsg.id,
      headers: { 'Authorization': `Bearer ${this.getAuthToken()}` },
      onMessage: (chunk, fullContent, meta) => {
        this.chatStore.appendStreamingChunk(chunk);
        if (meta) {
          this.chatStore.updateMessageMeta(assistantMsg.id, meta);
        }
      },
      onComplete: (result) => {
        this.chatStore.completeStreaming({
          references: result.references,
          eadlMeta: result.eadlMeta,
          usage: result.usage
        });

        // Update references panel
        this.$dispatch('references:update', {
          messageId: assistantMsg.id,
          references: result.references,
          eadlMeta: result.eadlMeta
        });
      },
      onError: (error) => {
        this.chatStore.errorStreaming(error.message);
        this.$dispatch('toast', { type: 'error', message: error.message });
      }
    });
  }
</script>
*/