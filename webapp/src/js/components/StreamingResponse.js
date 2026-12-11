/**
 * OLIGOBOT WebApp - Streaming Response Component
 * Handles Server-Sent Events (SSE) for real-time token streaming
 */

document.addEventListener('alpine:init', () => {
  Alpine.data('streamingResponse', () => ({
    // State
    eventSource: null,
    isConnected: false,
    isCompleted: false,
    buffer: '',
    messageId: null,
    abortSignal: null,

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
    startStream({ url, messageId, onMessage, onComplete, onError, headers = {} }) {
      this.stopStream(); // Stop any existing stream

      this.messageId = messageId;
      this.buffer = '';
      this.isCompleted = false;
      this.onMessage = onMessage;
      this.onComplete = onComplete;
      this.onError = onError;
      this.reconnectAttempts = 0;

      // Create abort controller for cleanup
      const controller = new AbortController();
      this.abortSignal = controller.signal;

      // Build URL with token if needed
      const streamUrl = new URL(url, window.location.origin);
      if (headers['Authorization']) {
        streamUrl.searchParams.set('token', headers['Authorization'].replace('Bearer ', ''));
      }

      try {
        this.eventSource = new EventSource(streamUrl.toString(), { withCredentials: true });

        this.eventSource.onopen = () => {
          this.isConnected = true;
          this.reconnectAttempts = 0;
        };

        this.eventSource.onmessage = (event) => {
          if (this.abortSignal?.aborted) return;

          try {
            const data = JSON.parse(event.data);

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
          } catch (e) {
            this.buffer += event.data;
            if (this.onMessage) this.onMessage(event.data, this.buffer);
          }
        };

        this.eventSource.onerror = (err) => {
          if (this.abortSignal?.aborted || this.isCompleted) {
            if (this.eventSource) {
              this.eventSource.close();
              this.eventSource = null;
            }
            return;
          }

          this.isConnected = false;

          if (this.eventSource?.readyState === EventSource.CLOSED) {
            if (this.reconnectAttempts < this.maxReconnectAttempts) {
              this.reconnectAttempts++;
              setTimeout(() => this.reconnect(url, headers), this.reconnectDelay * this.reconnectAttempts);
            } else {
              this.handleError(new Error('اتصال قطع شد. لطفاً مجدداً تلاش کنید.'));
            }
          }
        };
      } catch (err) {
        this.handleError(err);
      }
    },

    reconnect(url, headers) {
      if (this.abortSignal?.aborted) return;
      this.startStream({ url, messageId: this.messageId, onMessage: this.onMessage, onComplete: this.onComplete, onError: this.onError, headers });
    },

    handleComplete(data) {
      const finalContent = this.buffer || data.content || data.meta?.content || '';
      const onCompleteCb = this.onComplete;
      if (this.eventSource) {
        this.eventSource.close();
        this.eventSource = null;
      }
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
      if (this.eventSource) {
        this.eventSource.close();
        this.eventSource = null;
      }
      this.isConnected = false;
      this.cleanup();

      if (onErrorCb) {
        onErrorCb(error);
      }
    },

    stopStream() {
      if (this.eventSource) {
        this.eventSource.close();
        this.eventSource = null;
      }
      if (this.abortSignal) {
        // Can't abort EventSource, but we can track it
      }
      this.isConnected = false;
      this.cleanup();
    },

    cleanup() {
      this.eventSource = null;
      this.abortSignal = null;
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