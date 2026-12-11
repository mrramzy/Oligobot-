/**
 * OLIGOBOT WebApp - Markdown Rendering
 * Uses marked.js + DOMPurify for safe markdown rendering
 * Supports medical citations, tables, code blocks, math
 */

// ==========================================
// Configuration
// ==========================================

const MARKDOWN_OPTIONS = {
  breaks: true,
  gfm: true,
  headerIds: true,
  mangle: false,
  sanitize: false // We use DOMPurify separately
};

const PURIFY_CONFIG = {
  ADD_TAGS: [
    'details', 'summary', 'mark', 'kbd', 'sub', 'sup',
    'thead', 'tbody', 'tr', 'th', 'td',
    'math', 'mi', 'mo', 'mn', 'ms', 'mtext', 'mrow'
  ],
  ADD_ATTR: [
    'target', 'rel', 'data-*', 'aria-*', 'role',
    'class', 'id', 'style'
  ],
  ADD_URI_SAFE_ATTR: ['href', 'src'],
  FORBID_TAGS: ['script', 'style', 'iframe', 'object', 'embed'],
  FORBID_ATTR: ['on*', 'onerror', 'onload', 'onclick']
};

// ==========================================
// Custom Renderer Extensions
// ==========================================

/**
 * Initialize marked with custom renderers
 */
export function initMarkdown() {
  if (!window.marked) {
    console.warn('marked.js not loaded');
    return;
  }

  // Configure marked
  window.marked.setOptions(MARKDOWN_OPTIONS);

  // Custom renderers
  const renderer = new window.marked.Renderer();

  // --- Code blocks with copy button ---
  renderer.code = (code, infostring, escaped) => {
    const lang = (infostring || '').trim().split(/\s+/)[0];
    const langLabel = lang ? `<span class="code-lang">${escapeHtml(lang)}</span>` : '';
    const codeId = 'code-' + Math.random().toString(36).slice(2, 9);

    return `<div class="code-block">
      <div class="code-header">
        ${langLabel}
        <button class="copy-code-btn" data-code-id="${codeId}" aria-label="کپی کد">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect>
            <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path>
          </svg>
          <span>کپی</span>
        </button>
      </div>
      <pre><code id="${codeId}" class="language-${escapeHtml(lang)}">${escaped ? code : escapeHtml(code)}</code></pre>
    </div>`;
  };

  // --- Inline code ---
  renderer.codespan = (code) => {
    return `<code class="inline-code">${escapeHtml(code)}</code>`;
  };

  // --- Blockquote with citation style ---
  renderer.blockquote = (quote) => {
    return `<blockquote class="custom-blockquote">${quote}</blockquote>`;
  };

  // --- Links with target blank for external ---
  renderer.link = (href, title, text) => {
    const isExternal = href.startsWith('http') && !href.includes(window.location.origin);
    const target = isExternal ? ' target="_blank" rel="noopener noreferrer"' : '';
    const titleAttr = title ? ` title="${escapeHtml(title)}"` : '';
    return `<a href="${escapeHtml(href)}"${target}${titleAttr}>${text}</a>`;
  };

  // --- Images with lazy loading ---
  renderer.image = (href, title, text) => {
    const titleAttr = title ? ` title="${escapeHtml(title)}"` : '';
    const altAttr = text ? ` alt="${escapeHtml(text)}"` : '';
    return `<figure class="markdown-image">
      <img src="${escapeHtml(href)}"${altAttr}${titleAttr} loading="lazy">
      ${title ? `<figcaption>${escapeHtml(title)}</figcaption>` : ''}
    </figure>`;
  };

  // --- Tables with responsive wrapper ---
  renderer.table = (header, body) => {
    return `<div class="table-wrapper">
      <table class="markdown-table">
        <thead>${header}</thead>
        <tbody>${body}</tbody>
      </table>
    </div>`;
  };

  renderer.tablerow = (content) => {
    return `<tr>${content}</tr>`;
  };

  renderer.tablecell = (content, flags) => {
    const tag = flags.header ? 'th' : 'td';
    const align = flags.align ? ` style="text-align: ${flags.align}"` : '';
    return `<${tag}${align}>${content}</${tag}>`;
  };

  // --- Task lists ---
  renderer.listitem = (text, task, checked) => {
    if (task) {
      return `<li class="task-list-item">
        <input type="checkbox" ${checked ? 'checked' : ''} disabled>
        ${text}
      </li>`;
    }
    return `<li>${text}</li>`;
  };

  // --- Headings with anchor links ---
  renderer.heading = (text, level) => {
    const id = slugify(text);
    return `<h${level} id="${id}" class="markdown-heading">
      <a href="#${id}" class="heading-anchor" aria-label="لینک به این بخش">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M17 7l-5 5 5 5"></path>
        </svg>
      </a>
      ${text}
    </h${level}>`;
  };

  // Set custom renderer
  window.marked.use({ renderer });
}

// ==========================================
// Sanitize with DOMPurify
// ==========================================

/**
 * Sanitize HTML with DOMPurify
 * @param {string} html
 * @returns {string}
 */
export function sanitizeHtml(html) {
  if (!window.DOMPurify) {
    console.warn('DOMPurify not loaded, returning raw HTML');
    return html;
  }
  return window.DOMPurify.sanitize(html, PURIFY_CONFIG);
}

/**
 * Render markdown to safe HTML
 * @param {string} markdown
 * @returns {string}
 */
export function renderMarkdown(markdown) {
  if (!markdown) return '';
  if (!window.marked) {
    console.warn('marked.js not loaded');
    return escapeHtml(markdown);
  }
  const html = window.marked.parse(markdown);
  return sanitizeHtml(html);
}

/**
 * Render markdown incrementally (for streaming)
 * @param {string} markdown
 * @returns {string}
 */
export function renderMarkdownStreaming(markdown) {
  // For streaming, we render without sanitization for performance
  // Final sanitization happens when stream completes
  if (!window.marked) return escapeHtml(markdown);
  return window.marked.parse(markdown);
}

// ==========================================
// Medical Citation Processing
// ==========================================

/**
 * Process medical citations in format [Ref 1], [Ref 2], etc.
 * @param {string} text
 * @returns {string}
 */
export function processCitations(text) {
  // Pattern: [Ref 1], [Ref 2-3], [Ref 1, 2, 3]
  return text.replace(/\[Ref\s+([\d\s,\-]+)\]/gi, (match, refs) => {
    const refNumbers = refs.split(/[\s,\-]+/).filter(Boolean);
    const badges = refNumbers.map(num =>
      `<span class="citation-badge" data-ref="${num.trim()}">[${num.trim()}]</span>`
    ).join('');
    return `<span class="citation-group">${badges}</span>`;
  });
}

/**
 * Process reference links in format [1]: source - page - content
 * @param {string} text
 * @returns {string}
 */
export function processReferences(text) {
  // This is handled by the backend, but we can enhance display
  return text;
}

/**
 * Highlight medical terms
 * @param {string} html
 * @returns {string}
 */
export function highlightMedicalTerms(html) {
  const terms = [
    'هموگلوبین', 'لکوسیت', 'ترومبosit', 'ان‌ای‌آر', 'آی‌آن‌آر',
    'اسید یوریک', 'کرئاتینین', 'بیلیروبین', 'آلت', 'است',
    'البومین', 'گلوبولین', 'فری‌تی‌ن', 'تیراید', 'تی‌ال‌اچ',
    'hemoglobin', 'leukocyte', 'platelet', 'INR', 'ALT', 'AST',
    'bilirubin', 'creatinine', 'ferritin', 'TSH', 'T3', 'T4'
  ];

  const pattern = new RegExp(`\\b(${terms.join('|')})\\b`, 'gi');
  return html.replace(pattern, '<mark class="medical-term">$1</mark>');
}

// ==========================================
// Math Rendering (KaTeX support)
// ==========================================

/**
 * Process inline and block math
 * @param {string} html
 * @returns {string}
 */
export function processMath(html) {
  if (!window.renderMathInElement) return html;

  // We'll use a different approach - render math after DOM insertion
  return html;
}

/**
 * Render math in element
 * @param {HTMLElement} element
 */
export function renderMathInElement(element) {
  if (window.renderMathInElement) {
    window.renderMathInElement(element, {
      delimiters: [
        { left: '$$', right: '$$', display: true },
        { left: '$', right: '$', display: false },
        { left: '\\(', right: '\\)', display: false },
        { left: '\\[', right: '\\]', display: true }
      ],
      throwOnError: false
    });
  }
}

// ==========================================
// Post-render enhancements
// ==========================================

/**
 * Apply all post-render enhancements to rendered content
 * @param {HTMLElement} container
 */
export function enhanceRenderedContent(container) {
  // Add copy buttons to code blocks
  container.querySelectorAll('.copy-code-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      const codeId = btn.dataset.codeId;
      const codeEl = document.getElementById(codeId);
      if (codeEl) {
        navigator.clipboard.writeText(codeEl.textContent);
        btn.innerHTML = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="20 6 9 17 4 12"></polyline></svg><span>کپی شد</span>';
        btn.classList.add('copied');
        setTimeout(() => {
          btn.innerHTML = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path></svg><span>کپی</span>';
          btn.classList.remove('copied');
        }, 2000);
      }
    });
  });

  // Make tables responsive
  container.querySelectorAll('.markdown-table').forEach(table => {
    if (!table.parentElement.classList.contains('table-wrapper')) {
      const wrapper = document.createElement('div');
      wrapper.className = 'table-wrapper';
      table.parentNode.insertBefore(wrapper, table);
      wrapper.appendChild(table);
    }
  });

  // Add target blank to external links
  container.querySelectorAll('a[href^="http"]').forEach(link => {
    if (!link.href.includes(window.location.origin)) {
      link.setAttribute('target', '_blank');
      link.setAttribute('rel', 'noopener noreferrer');
    }
  });

  // Highlight medical terms
  // Note: This might interfere with code blocks, so be selective
  const textNodes = getTextNodes(container);
  textNodes.forEach(node => {
    if (!node.parentElement.closest('pre, code, .inline-code')) {
      const highlighted = highlightMedicalTerms(node.textContent);
      if (highlighted !== node.textContent) {
        const span = document.createElement('span');
        span.innerHTML = highlighted;
        node.parentNode.replaceChild(span, node);
      }
    }
  });

  // Render math
  renderMathInElement(container);
}

/**
 * Get all text nodes in container
 * @param {HTMLElement} container
 * @returns {Text[]}
 */
function getTextNodes(container) {
  const walker = document.createTreeWalker(
    container,
    NodeFilter.SHOW_TEXT,
    null,
    false
  );
  const nodes = [];
  let node;
  while (node = walker.nextNode()) {
    nodes.push(node);
  }
  return nodes;
}

// ==========================================
// Slugify helper (for heading anchors)
// ==========================================

function slugify(text) {
  return text
    .toLowerCase()
    .trim()
    .replace(/[^\w\s-]/g, '')
    .replace(/[\s_-]+/g, '-')
    .replace(/^-+|-+$/g, '');
}

function escapeHtml(str) {
  const div = document.createElement('div');
  div.textContent = str;
  return div.innerHTML;
}

// ==========================================
// Export
// ==========================================

export const markdown = {
  init: initMarkdown,
  render: renderMarkdown,
  renderStreaming: renderMarkdownStreaming,
  sanitize: sanitizeHtml,
  processCitations,
  processReferences,
  highlightMedicalTerms,
  enhanceRenderedContent,
  renderMathInElement
};

window.markdown = markdown;
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', () => initMarkdown());
} else {
  initMarkdown();
}
export default markdown;