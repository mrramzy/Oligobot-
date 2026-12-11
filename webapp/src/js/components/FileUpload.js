/**
 * OLIGOBOT WebApp - File Upload Component
 * Handles PDF, DOCX, TXT file uploads with drag-drop
 */

document.addEventListener('alpine:init', () => {
  Alpine.data('fileUpload', () => ({
    // State
    file: null,
    previewUrl: null,
    isDragging: false,
    uploadProgress: 0,
    isUploading: false,
    error: null,
    extractedText: '',

    // Options
    maxSize: 20 * 1024 * 1024, // 20MB
    acceptedTypes: [
      'application/pdf',
      'application/vnd.openxmlformats-officedocument.wordprocessingml.document', // DOCX
      'text/plain',
      'application/msword' // DOC (legacy)
    ],
    acceptedExtensions: ['.pdf', '.docx', '.doc', '.txt'],

    init() {
      this.setupDragDrop();
    },

    setupDragDrop() {
      this.$watch('isDragging', (val) => {
        this.$el.classList.toggle('drag-active', val);
      });
    },

    // ==========================================
    // File Selection
    // ==========================================

    handleFileSelect(event) {
      const file = event.target.files[0];
      if (file) this.processFile(file);
      event.target.value = '';
    },

    handleDrop(event) {
      event.preventDefault();
      this.isDragging = false;
      const file = event.dataTransfer.files[0];
      if (file) this.processFile(file);
    },

    handleDragOver(event) {
      event.preventDefault();
      event.stopPropagation();
      this.isDragging = true;
    },

    handleDragLeave(event) {
      event.preventDefault();
      event.stopPropagation();
      this.isDragging = false;
    },

    processFile(file) {
      this.error = null;
      this.extractedText = '';

      // Validate extension
      const ext = '.' + file.name.split('.').pop().toLowerCase();
      if (!this.acceptedExtensions.includes(ext)) {
        this.error = 'فرمت فایل پشتیبانی نمی‌شود. از PDF، DOCX یا TXT استفاده کنید.';
        this.$dispatch('toast', { type: 'error', message: this.error });
        return;
      }

      // Validate type
      if (!this.acceptedTypes.includes(file.type) && !this.acceptedExtensions.includes(ext)) {
        this.error = 'نوع فایل معتبر نیست.';
        this.$dispatch('toast', { type: 'error', message: this.error });
        return;
      }

      // Validate size
      if (file.size > this.maxSize) {
        this.error = `حجم فایل نباید بیشتر از ${this.formatBytes(this.maxSize)} باشد.`;
        this.$dispatch('toast', { type: 'error', message: this.error });
        return;
      }

      this.file = file;
      this.previewUrl = URL.createObjectURL(file);

      // Extract text preview for text files
      if (file.type === 'text/plain') {
        this.extractTextPreview(file);
      }

      this.$dispatch('file:selected', { file, previewUrl: this.previewUrl, extractedText: this.extractedText });
    },

    async extractTextPreview(file) {
      try {
        const text = await file.text();
        this.extractedText = text.slice(0, 5000); // First 5000 chars
      } catch (e) {
        console.warn('Could not extract text preview:', e);
      }
    },

    // ==========================================
    // Actions
    // ==========================================

    removeFile() {
      if (this.previewUrl) {
        URL.revokeObjectURL(this.previewUrl);
      }
      this.file = null;
      this.previewUrl = null;
      this.extractedText = '';
      this.error = null;
      this.$dispatch('file:removed');
    },

    async uploadFile() {
      if (!this.file) return;

      this.isUploading = true;
      this.uploadProgress = 25;

      try {
        const formData = new FormData();
        formData.append('document', this.file);
        const authH = window.auth?.getAuthHeaders ? window.auth.getAuthHeaders() : {};
        delete authH['Content-Type'];

        const response = await fetch('/api/v1/upload/document', {
          method: 'POST',
          headers: authH,
          body: formData
        });

        if (!response.ok) throw new Error('آپلود ناموفق بود');

        const data = await response.json();
        this.uploadProgress = 100;
        this.$dispatch('file:uploaded', { fileId: data.file_id || data.document_id, text: data.extracted_text });
        this.$dispatch('toast', { type: 'success', message: 'فایل آپلود شد' });
        this.removeFile();
      } catch (err) {
        this.error = err.message;
        this.$dispatch('toast', { type: 'error', message: 'آپلود فایل ناموفق: ' + err.message });
      } finally {
        this.isUploading = false;
        this.uploadProgress = 0;
      }
    },

    async analyzeFile() {
      if (!this.file) return;

      this.isUploading = true;
      this.uploadProgress = 30;
      const fileName = this.file.name;

      try {
        const formData = new FormData();
        formData.append('document', this.file);
        const authH = window.auth?.getAuthHeaders ? window.auth.getAuthHeaders() : {};
        delete authH['Content-Type'];

        const response = await fetch('/api/v1/analyze-document', {
          method: 'POST',
          headers: authH,
          body: formData
        });

        if (!response.ok) throw new Error('تحلیل فایل ناموفق بود');

        const data = await response.json();
        this.uploadProgress = 100;

        this.$store.chatStore.addUserMessage(`📄 ارسال فایل برای تحلیل: ${fileName}`, { hasFile: true, documentUrl: data.url });
        this.$store.chatStore.addAssistantMessage(data.analysis || data.extracted_text || 'فایل پردازش شد.');
        this.$store.uiStore.closeModal();
        this.removeFile();
      } catch (err) {
        this.error = err.message;
        this.$dispatch('toast', { type: 'error', message: err.message });
      } finally {
        this.isUploading = false;
        this.uploadProgress = 0;
      }
    },

    // ==========================================
    // Helpers
    // ==========================================

    formatBytes(bytes) {
      if (bytes === 0) return '0 بایت';
      const k = 1024;
      const sizes = ['بایت', 'کیلوبایت', 'مگابایت', 'گیگابایت'];
      const i = Math.floor(Math.log(bytes) / Math.log(k));
      return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i];
    },

    getFileIcon() {
      if (!this.file) return '📄';
      const ext = '.' + this.file.name.split('.').pop().toLowerCase();
      switch (ext) {
        case '.pdf': return '📕';
        case '.docx':
        case '.doc': return '📘';
        case '.txt': return '📝';
        default: return '📄';
      }
    },

    getFileTypeLabel() {
      if (!this.file) return '';
      const typeMap = {
        'application/pdf': 'PDF',
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document': 'Word (DOCX)',
        'application/msword': 'Word (DOC)',
        'text/plain': 'متنی (TXT)'
      };
      return typeMap[this.file.type] || this.file.type;
    }
  }));
});

/*
<!-- File Upload Dropzone -->
<div x-data="fileUpload()" class="file-upload" @dragenter.prevent="isDragging = true" @dragover.prevent="isDragging = true" @dragleave.prevent="isDragging = false" @drop.prevent="handleDrop($event)">
  <!-- File Input -->
  <input type="file" class="sr-only" accept=".pdf,.docx,.doc,.txt" @change="handleFileSelect" :disabled="file" ref="fileInput">

  <!-- Preview -->
  <template x-if="file">
    <div class="file-preview" style="border: 1px solid var(--color-border-light); border-radius: var(--radius-md); overflow: hidden; background: var(--color-bg-primary);">
      <div style="display: flex; align-items: center; gap: 12px; padding: 12px;">
        <span style="font-size: 2.5rem;" x-text="getFileIcon()"></span>
        <div style="flex: 1; min-width: 0;">
          <div style="font-weight: 500; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;" x-text="file.name"></div>
          <div style="font-size: 0.75rem; color: var(--color-text-tertiary); display: flex; gap: 12px; margin-top: 2px;">
            <span x-text="getFileTypeLabel()"></span>
            <span x-text="formatBytes(file.size)"></span>
          </div>
        </div>
        <div style="display: flex; gap: 4px;">
          <button type="button" class="btn btn-ghost btn-sm" @click="$refs.fileInput.click()" title="تغییر فایل">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M17 3a2.828 2.828 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5L17 3z"></path>
            </svg>
          </button>
          <button type="button" class="btn btn-ghost btn-sm" style="color: var(--color-error);" @click="removeFile()" title="حذف">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <line x1="18" y1="6" x2="6" y2="18"></line>
              <line x1="6" y1="6" x2="18" y2="18"></line>
            </svg>
          </button>
        </div>
      </div>

      <!-- Text Preview for text files -->
      <template x-if="extractedText">
        <div style="border-top: 1px solid var(--color-border-light); padding: 12px; background: var(--color-bg-secondary);">
          <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; font-size: 0.75rem; color: var(--color-text-tertiary);">
            <span>پیش‌نمایش متن استخراج شده</span>
            <button class="btn btn-ghost btn-sm" @click="copyToClipboard(extractedText)">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="inline-block ml-1">
                <rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect>
                <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path>
              </svg>
              کپی
            </button>
          </div>
          <pre style="font-size: 0.7rem; max-height: 150px; overflow: auto; white-space: pre-wrap; word-break: break-word; font-family: inherit;" x-text="extractedText"></pre>
        </div>
      </template>
    </div>
  </template>

  <!-- Empty State / Dropzone -->
  <template x-if="!file">
    <div class="dropzone" :class="{ 'drag-active': isDragging }" style="border: 2px dashed var(--color-border-medium); border-radius: var(--radius-lg); padding: 24px; text-align: center; transition: all var(--transition-fast); cursor: pointer;" @click="$refs.fileInput.click()">
      <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" style="color: var(--color-text-muted); margin: 0 auto 12px;">
        <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>
        <polyline points="14 2 14 8 20 8"></polyline>
        <line x1="16" y1="13" x2="8" y2="13"></line>
        <line x1="16" y1="17" x2="8" y2="17"></line>
        <polyline points="10 9 9 9 8 9"></polyline>
      </svg>
      <p style="color: var(--color-text-secondary); margin-bottom: 4px;">فایل را اینجا بکشید یا کلیک کنید</p>
      <p style="font-size: 0.75rem; color: var(--color-text-muted);">PDF، DOCX، TXT — حداکثر ۲۰ مگابایت</p>
    </div>
  </template>

  <!-- Upload Progress -->
  <template x-if="isUploading">
    <div style="margin-top: 8px;">
      <div style="display: flex; justify-content: space-between; font-size: 0.75rem; margin-bottom: 4px;">
        <span>در حال آپلود...</span>
        <span x-text="uploadProgress + '%'"></span>
      </div>
      <div style="height: 4px; background: var(--color-bg-tertiary); border-radius: var(--radius-full); overflow: hidden;">
        <div style="height: 100%; background: var(--color-primary); border-radius: var(--radius-full); transition: width 0.3s;" :style="{ width: uploadProgress + '%' }"></div>
      </div>
    </div>
  </template>

  <!-- Error -->
  <template x-if="error && !file">
    <div style="margin-top: 8px; padding: 8px 12px; background: #fee2e2; border: 1px solid #fecaca; border-radius: var(--radius-md); color: #991b1b; font-size: 0.8125rem; display: flex; align-items: center; justify-content: space-between;">
      <span x-text="error"></span>
      <button @click="error = null" style="color: #991b1b; opacity: 0.6;">✕</button>
    </div>
  </template>
</div>
*/