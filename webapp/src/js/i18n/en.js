/**
 * OLIGOBOT WebApp - English (en) Translations & i18n Helper
 */

export const en = {
  app: {
    name: 'OLIGOBOT',
    subtitle: 'Clinical Laboratory Knowledge Engine',
    version: '10.0 Beta',
    loading: 'Loading...',
    offline: 'You are offline',
    online: 'Connection restored'
  },
  nav: {
    chat: 'Chat',
    history: 'History',
    favorites: 'Favorites',
    eadl: 'Expert Panel',
    settings: 'Settings',
    newChat: 'New Chat'
  },
  chat: {
    placeholder: 'Ask your clinical laboratory question...',
    send: 'Send',
    stop: 'Stop',
    copy: 'Copy',
    copied: 'Copied',
    delete: 'Delete',
    retry: 'Retry',
    share: 'Share',
    favorite: 'Toggle Favorite',
    references: 'References',
    suggestions: 'Suggested Queries',
    welcomeTitle: 'Welcome to OLIGOBOT',
    welcomeSubtitle: 'AI assistant for clinical lab interpretation, hematology, pathology, and referenced medical guidance'
  },
  upload: {
    image: 'Upload Image',
    file: 'Upload File',
    camera: 'Camera',
    analyze: 'Analyze with AI',
    dropImage: 'Drop image here or click to browse',
    dropFile: 'Drop document here or click to browse'
  },
  subscription: {
    title: 'Subscription & Quota',
    currentPlan: 'Current Plan',
    remaining: 'Remaining queries today',
    unlimited: 'Unlimited',
    upgrade: 'Upgrade Plan',
    free: 'Free',
    basic: 'Basic',
    pro: 'Pro',
    enterprise: 'Enterprise'
  },
  career: {
    title: 'Clinical Specialization',
    subtitle: 'Responses will be tailored to your professional role',
    save: 'Save Specialization'
  },
  settings: {
    title: 'Settings',
    theme: 'Theme',
    themeSystem: 'System',
    themeLight: 'Light',
    themeDark: 'Dark',
    language: 'Language',
    showReferences: 'Show References',
    compactMode: 'Compact Mode',
    autoScroll: 'Auto Scroll',
    clearHistory: 'Clear Chat History',
    exportHistory: 'Export History (JSON)'
  },
  eadl: {
    title: 'EADL Expert Panel',
    pending: 'Pending',
    reviewed: 'Reviewed',
    consensus: 'Consensus',
    approve: 'Approve',
    reject: 'Reject',
    correct: 'Correct',
    requestAccess: 'Request Expert Access'
  },
  common: {
    close: 'Close',
    cancel: 'Cancel',
    confirm: 'Confirm',
    save: 'Save',
    search: 'Search...'
  }
};

window.OLIGOBOT_I18N = window.OLIGOBOT_I18N || {};
window.OLIGOBOT_I18N.en = en;

window.t = function t(path, lang) {
  const activeLang = lang || localStorage.getItem('oligobot_lang') || document.documentElement.lang || 'fa';
  const dict = window.OLIGOBOT_I18N[activeLang] || window.OLIGOBOT_I18N.fa || en;
  const parts = path.split('.');
  let cur = dict;
  for (const p of parts) {
    if (cur && Object.prototype.hasOwnProperty.call(cur, p)) {
      cur = cur[p];
    } else {
      return path;
    }
  }
  return cur;
};

export default en;
