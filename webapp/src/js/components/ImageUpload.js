/**
 * OLIGOBOT WebApp - Image Upload Component
 * Handles camera capture, gallery selection, drag-drop, preview
 */

document.addEventListener('alpine:init', () => {
  Alpine.data('imageUpload', () => ({
    // State
    imageFile: null,
    previewUrl: null,
    isDragging: false,
    uploadProgress: 0,
    isUploading: false,
    error: null,

    // Camera
    stream: null,
    facingMode: 'environment', // 'user' for front, 'environment' for back
    showCamera: false,

    // Options
    maxSize: 10 * 1024 * 1024, // 10MB
    acceptedTypes: ['image/jpeg', 'image/png', 'image/webp', 'image/heic'],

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
      // Reset input to allow selecting same file again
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

      // Validate type
      if (!this.acceptedTypes.includes(file.type)) {
        this.error = 'فرمت فایل پشتیبانی نمی‌شود. از JPEG, PNG, WebP یا HEIC استفاده کنید.';
        this.$dispatch('toast', { type: 'error', message: this.error });
        return;
      }

      // Validate size
      if (file.size > this.maxSize) {
        this.error = `حجم فایل نباید بیشتر از ${this.formatBytes(this.maxSize)} باشد.`;
        this.$dispatch('toast', { type: 'error', message: this.error });
        return;
      }

      this.imageFile = file;
      this.previewUrl = URL.createObjectURL(file);

      // Notify parent
      this.$dispatch('image:selected', { file, previewUrl: this.previewUrl });
    },

    // ==========================================
    // Camera Capture
    // ==========================================

    async openCamera() {
      try {
        this.stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: this.facingMode, width: { ideal: 1920 }, height: { ideal: 1080 } }
        });
        this.showCamera = true;
        this.$nextTick(() => {
          const video = this.$refs.cameraVideo;
          if (video) video.srcObject = this.stream;
        });
      } catch (err) {
        this.error = 'دسترسی به دوربین امکان‌پذیر نیست: ' + err.message;
        this.$dispatch('toast', { type: 'error', message: this.error });
      }
    },

    closeCamera() {
      if (this.stream) {
        this.stream.getTracks().forEach(track => track.stop());
        this.stream = null;
      }
      this.showCamera = false;
    },

    switchCamera() {
      this.facingMode = this.facingMode === 'environment' ? 'user' : 'environment';
      this.closeCamera();
      this.openCamera();
    },

    capturePhoto() {
      const video = this.$refs.cameraVideo;
      const canvas = this.$refs.cameraCanvas;
      if (!video || !canvas) return;

      canvas.width = video.videoWidth;
      canvas.height = video.videoHeight;
      const ctx = canvas.getContext('2d');
      ctx.drawImage(video, 0, 0);

      canvas.toBlob((blob) => {
        if (blob) {
          const file = new File([blob], `capture-${Date.now()}.jpg`, { type: 'image/jpeg' });
          this.processFile(file);
          this.closeCamera();
        }
      }, 'image/jpeg', 0.9);
    },

    // ==========================================
    // Preview & Actions
    // ==========================================

    removeImage() {
      if (this.previewUrl) {
        URL.revokeObjectURL(this.previewUrl);
      }
      this.imageFile = null;
      this.previewUrl = null;
      this.error = null;
      this.$dispatch('image:removed');
    },

    expectedCategory: '',

    async uploadImage() {
      if (!this.imageFile) return;

      this.isUploading = true;
      this.uploadProgress = 25;

      try {
        const formData = new FormData();
        formData.append('image', this.imageFile);
        const authH = window.auth?.getAuthHeaders ? window.auth.getAuthHeaders() : {};
        delete authH['Content-Type'];

        const response = await fetch('/api/v1/upload/image', {
          method: 'POST',
          headers: authH,
          body: formData
        });

        if (!response.ok) throw new Error('آپلود ناموفق بود');

        const data = await response.json();
        this.uploadProgress = 100;
        this.$dispatch('image:uploaded', { url: data.url, fileId: data.file_id || data.image_id });
        this.$dispatch('toast', { type: 'success', message: 'تصویر آپلود شد' });
        this.removeImage();
      } catch (err) {
        this.error = err.message;
        this.$dispatch('toast', { type: 'error', message: 'آپلود تصویر ناموفق: ' + err.message });
      } finally {
        this.isUploading = false;
        this.uploadProgress = 0;
      }
    },

    async analyzeImage() {
      if (!this.imageFile) return;

      this.isUploading = true;
      this.uploadProgress = 30;
      const fileName = this.imageFile.name;

      try {
        const formData = new FormData();
        formData.append('image', this.imageFile);
        if (this.expectedCategory) {
          formData.append('expected_category', this.expectedCategory);
        }
        const authH = window.auth?.getAuthHeaders ? window.auth.getAuthHeaders() : {};
        delete authH['Content-Type'];

        const response = await fetch('/api/v1/analyze-image', {
          method: 'POST',
          headers: authH,
          body: formData
        });

        if (!response.ok) throw new Error('تحلیل تصویر ناموفق بود');

        const data = await response.json();
        this.uploadProgress = 100;

        this.$store.chatStore.addUserMessage(`🖼️ ارسال تصویر برای تحلیل: ${fileName}`, { hasImage: true, imageUrl: data.url });
        this.$store.chatStore.addAssistantMessage(data.analysis || data.findings || 'تحلیل تصویر انجام شد.');
        this.$store.uiStore.closeModal();
        this.removeImage();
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

    getFileIcon(type) {
      if (type.startsWith('image/')) return '🖼️';
      return '📄';
    }
  }));
});

/*
<!-- Image Upload Dropzone -->
<div x-data="imageUpload()" class="image-upload" @dragenter.prevent="isDragging = true" @dragover.prevent="isDragging = true" @dragleave.prevent="isDragging = false" @drop.prevent="handleDrop($event)">
  <!-- Camera Button -->
  <button type="button" class="input-btn" @click="openCamera()" :disabled="imageFile" title="دوربین">
    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
      <path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"></path>
      <circle cx="12" cy="12" r="4"></circle>
    </svg>
  </button>

  <!-- File Input -->
  <input type="file" class="sr-only" accept="image/*" @change="handleFileSelect" :disabled="imageFile" ref="fileInput">

  <!-- Preview -->
  <template x-if="imageFile">
    <div class="image-preview" style="position: relative; margin: 8px 0; border-radius: var(--radius-md); overflow: hidden; border: 1px solid var(--color-border-light);">
      <img :src="previewUrl" alt="پیش‌نمایش" style="max-width: 100%; height: auto; display: block;">
      <div style="position: absolute; top: 8px; left: 8px; display: flex; gap: 4px;">
        <button type="button" class="btn btn-sm" style="background: rgba(0,0,0,0.6); color: white;" @click="$refs.fileInput.click()" title="تغییر تصویر">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M17 3a2.828 2.828 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5L17 3z"></path>
          </svg>
        </button>
        <button type="button" class="btn btn-sm" style="background: rgba(239,68,68,0.9); color: white;" @click="removeImage()" title="حذف">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <line x1="18" y1="6" x2="6" y2="18"></line>
            <line x1="6" y1="6" x2="18" y2="18"></line>
          </svg>
        </button>
      </div>
      <div style="padding: 8px; background: var(--color-bg-secondary); border-top: 1px solid var(--color-border-light); font-size: 0.75rem; color: var(--color-text-tertiary); display: flex; justify-content: space-between;">
        <span x-text="imageFile.name"></span>
        <span x-text="formatBytes(imageFile.size)"></span>
      </div>
    </div>
  </template>

  <!-- Camera Modal -->
  <template x-if="showCamera">
    <div class="modal-overlay open" style="z-index: 1000;" @click.self="closeCamera()">
      <div class="modal" style="max-width: 100%; max-height: 100%; border-radius: 0; margin: 0;">
        <div class="modal-header" style="position: sticky; top: 0; z-index: 10;">
          <h3 class="modal-title">دوربین</h3>
          <div style="display: flex; gap: 8px;">
            <button class="icon-btn" @click="switchCamera()" title="تغییر دوربین">
              <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"></path>
              </svg>
            </button>
            <button class="icon-btn" @click="closeCamera()">
              <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <line x1="18" y1="6" x2="6" y2="18"></line>
                <line x1="6" y1="6" x2="18" y2="18"></line>
              </svg>
            </button>
          </div>
        </div>
        <div style="position: relative; background: #000;">
          <video ref="cameraVideo" autoplay playsinline style="width: 100%; height: 60vh; object-fit: cover;"></video>
          <canvas ref="cameraCanvas" style="display: none;"></canvas>
          <div style="position: absolute; bottom: 20px; left: 50%; transform: translateX(-50%);">
            <button type="button" class="btn btn-lg" style="width: 72px; height: 72px; border-radius: 50%; padding: 0; background: white; border: 4px solid var(--color-bg-primary);" @click="capturePhoto()">
              <span style="width: 56px; height: 56px; border-radius: 50%; background: var(--color-primary); display: block;"></span>
            </button>
          </div>
        </div>
      </div>
    </div>
  </template>

  <!-- Empty State / Dropzone -->
  <template x-if="!imageFile && !showCamera">
    <div class="dropzone" :class="{ 'drag-active': isDragging }" style="border: 2px dashed var(--color-border-medium); border-radius: var(--radius-lg); padding: 24px; text-align: center; transition: all var(--transition-fast); cursor: pointer;" @click="$refs.fileInput.click()">
      <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" style="color: var(--color-text-muted); margin: 0 auto 12px;">
        <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path>
        <polyline points="17 8 12 3 7 8"></polyline>
        <line x1="12" y1="3" x2="12" y2="15"></line>
      </svg>
      <p style="color: var(--color-text-secondary); margin-bottom: 4px;">تصویر را اینجا بکشید یا کلیک کنید</p>
      <p style="font-size: 0.75rem; color: var(--color-text-muted);">JPEG, PNG, WebP, HEIC — حداکثر ۱۰ مگابایت</p>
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
  <template x-if="error && !imageFile">
    <div style="margin-top: 8px; padding: 8px 12px; background: #fee2e2; border: 1px solid #fecaca; border-radius: var(--radius-md); color: #991b1b; font-size: 0.8125rem; display: flex; align-items: center; justify-content: space-between;">
      <span x-text="error"></span>
      <button @click="error = null" style="color: #991b1b; opacity: 0.6;">✕</button>
    </div>
  </template>
</div>
*/