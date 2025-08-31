/**
 * 🚀 Modern JavaScript Components for ATRP Webapp
 * Lightweight, vanilla JS components with modern features
 */

// ===== UTILITY FUNCTIONS =====
const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => document.querySelectorAll(selector);

const debounce = (func, delay) => {
    let timeoutId;
    return (...args) => {
        clearTimeout(timeoutId);
        timeoutId = setTimeout(() => func.apply(null, args), delay);
    };
};

const throttle = (func, delay) => {
    let lastCall = 0;
    return (...args) => {
        const now = new Date().getTime();
        if (now - lastCall < delay) return;
        lastCall = now;
        return func(...args);
    };
};

// ===== TOAST NOTIFICATION SYSTEM =====
class ToastManager {
    constructor() {
        this.container = this.createContainer();
        this.toasts = new Set();
    }

    createContainer() {
        let container = $('#toast-container');
        if (!container) {
            container = document.createElement('div');
            container.id = 'toast-container';
            container.className = 'fixed top-4 right-4 z-50 space-y-2';
            container.style.cssText = `
                position: fixed;
                top: 1rem;
                right: 1rem;
                z-index: 1000;
                display: flex;
                flex-direction: column;
                gap: 0.5rem;
                pointer-events: none;
            `;
            document.body.appendChild(container);
        }
        return container;
    }

    show(message, type = 'info', duration = 5000) {
        const toast = this.createToast(message, type);
        this.container.appendChild(toast);
        this.toasts.add(toast);

        // Animate in
        requestAnimationFrame(() => {
            toast.style.transform = 'translateX(0)';
            toast.style.opacity = '1';
        });

        // Auto remove
        if (duration > 0) {
            setTimeout(() => this.remove(toast), duration);
        }

        return toast;
    }

    createToast(message, type) {
        const icons = {
            success: '✅',
            error: '❌',
            warning: '⚠️',
            info: 'ℹ️'
        };

        const colors = {
            success: 'bg-green-50 text-green-800 border-green-200',
            error: 'bg-red-50 text-red-800 border-red-200',
            warning: 'bg-yellow-50 text-yellow-800 border-yellow-200',
            info: 'bg-blue-50 text-blue-800 border-blue-200'
        };

        const toast = document.createElement('div');
        toast.className = `toast ${colors[type] || colors.info}`;
        toast.style.cssText = `
            display: flex;
            align-items: center;
            gap: 0.75rem;
            padding: 1rem 1.5rem;
            background: white;
            border: 1px solid var(--gray-200);
            border-radius: 0.75rem;
            box-shadow: 0 10px 15px -3px rgb(0 0 0 / 0.1);
            transform: translateX(100%);
            opacity: 0;
            transition: all 0.3s ease-in-out;
            pointer-events: auto;
            max-width: 400px;
            min-width: 300px;
        `;

        toast.innerHTML = `
            <span class="toast-icon" style="font-size: 1.25rem;">${icons[type] || icons.info}</span>
            <span class="toast-message" style="flex: 1; font-weight: 500;">${message}</span>
            <button class="toast-close" style="
                background: none;
                border: none;
                font-size: 1.25rem;
                cursor: pointer;
                padding: 0;
                color: var(--gray-400);
                transition: color 0.2s;
            ">×</button>
        `;

        // Close button event
        toast.querySelector('.toast-close').addEventListener('click', () => {
            this.remove(toast);
        });

        return toast;
    }

    remove(toast) {
        if (!this.toasts.has(toast)) return;

        toast.style.transform = 'translateX(100%)';
        toast.style.opacity = '0';

        setTimeout(() => {
            if (toast.parentNode) {
                toast.parentNode.removeChild(toast);
            }
            this.toasts.delete(toast);
        }, 300);
    }

    success(message, duration) {
        return this.show(message, 'success', duration);
    }

    error(message, duration) {
        return this.show(message, 'error', duration);
    }

    warning(message, duration) {
        return this.show(message, 'warning', duration);
    }

    info(message, duration) {
        return this.show(message, 'info', duration);
    }
}

// ===== MODAL SYSTEM =====
class Modal {
    constructor(modalId) {
        this.modal = $(modalId);
        if (!this.modal) {
            console.warn(`Modal ${modalId} not found`);
            return;
        }
        this.overlay = this.modal.querySelector('.modal-overlay');
        this.content = this.modal.querySelector('.modal-content');
        this.isOpen = false;
        this.setupEventListeners();
    }

    setupEventListeners() {
        // Close on overlay click
        if (this.overlay) {
            this.overlay.addEventListener('click', (e) => {
                if (e.target === this.overlay) {
                    this.close();
                }
            });
        }

        // Close on escape key
        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape' && this.isOpen) {
                this.close();
            }
        });

        // Close buttons
        this.modal.querySelectorAll('[data-modal-close]').forEach(btn => {
            btn.addEventListener('click', () => this.close());
        });
    }

    open() {
        if (this.isOpen) return;
        
        this.isOpen = true;
        this.modal.classList.add('active');
        document.body.style.overflow = 'hidden';

        // Animate in
        if (this.content) {
            this.content.style.transform = 'scale(0.9)';
            this.content.style.opacity = '0';
            
            requestAnimationFrame(() => {
                this.content.style.transition = 'all 0.3s ease-out';
                this.content.style.transform = 'scale(1)';
                this.content.style.opacity = '1';
            });
        }

        // Emit custom event
        this.modal.dispatchEvent(new CustomEvent('modal:open'));
    }

    close() {
        if (!this.isOpen) return;
        
        this.isOpen = false;

        if (this.content) {
            this.content.style.transform = 'scale(0.9)';
            this.content.style.opacity = '0';
        }

        setTimeout(() => {
            this.modal.classList.remove('active');
            document.body.style.overflow = '';
        }, 300);

        // Emit custom event
        this.modal.dispatchEvent(new CustomEvent('modal:close'));
    }

    toggle() {
        this.isOpen ? this.close() : this.open();
    }
}

// ===== ENHANCED SEARCH MANAGER =====
class EnhancedSearchManager {
    constructor(options = {}) {
        this.searchInput = options.searchInput || $('#searchInput');
        this.resultsContainer = options.resultsContainer || $('#results');
        this.loadingElement = options.loadingElement || $('#loading');
        this.debounceDelay = options.debounceDelay || 300;
        this.minQueryLength = options.minQueryLength || 2;
        
        this.currentQuery = '';
        this.isSearching = false;
        this.abortController = null;
        
        this.setupEventListeners();
        this.toast = new ToastManager();
    }

    setupEventListeners() {
        if (!this.searchInput) return;

        // Debounced search input
        const debouncedSearch = debounce((query) => {
            this.handleSearch(query);
        }, this.debounceDelay);

        this.searchInput.addEventListener('input', (e) => {
            const query = e.target.value.trim();
            if (query !== this.currentQuery) {
                this.currentQuery = query;
                debouncedSearch(query);
            }
        });

        // Search on enter
        this.searchInput.addEventListener('keydown', (e) => {
            if (e.key === 'Enter') {
                e.preventDefault();
                this.handleSearch(this.currentQuery, true);
            }
        });
    }

    async handleSearch(query, forceSearch = false) {
        if (!forceSearch && query.length < this.minQueryLength) {
            this.clearResults();
            return;
        }

        // Cancel previous search
        if (this.abortController) {
            this.abortController.abort();
        }

        this.abortController = new AbortController();
        this.isSearching = true;
        this.showLoading();

        try {
            const response = await fetch('/api/search', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({ 
                    query,
                    timestamp: Date.now()
                }),
                signal: this.abortController.signal
            });

            if (!response.ok) {
                throw new Error(`Search failed: ${response.statusText}`);
            }

            const results = await response.json();
            this.displayResults(results);
            
            if (results.success) {
                this.toast.success('Search completed successfully');
            }

        } catch (error) {
            if (error.name !== 'AbortError') {
                console.error('Search error:', error);
                this.showError(error.message);
                this.toast.error('Search failed. Please try again.');
            }
        } finally {
            this.isSearching = false;
            this.hideLoading();
            this.abortController = null;
        }
    }

    showLoading() {
        if (this.loadingElement) {
            this.loadingElement.style.display = 'block';
        }
    }

    hideLoading() {
        if (this.loadingElement) {
            this.loadingElement.style.display = 'none';
        }
    }

    displayResults(results) {
        if (!this.resultsContainer) return;

        if (results.success && results.data) {
            this.resultsContainer.innerHTML = this.renderResults(results.data);
            this.animateResults();
        } else {
            this.showError(results.error || 'No results found');
        }
    }

    renderResults(data) {
        // Implement based on your search result structure
        return `
            <div class="search-results animate-fade-in-up">
                <h3 class="h4 mb-4">Search Results</h3>
                <div class="results-grid">
                    ${Array.isArray(data) ? data.map(this.renderResultItem).join('') : data}
                </div>
            </div>
        `;
    }

    renderResultItem(item, index) {
        return `
            <div class="card result-item" style="animation-delay: ${index * 100}ms">
                <div class="card-body">
                    <h4 class="h5">${item.title || 'Result'}</h4>
                    <p class="text-sm text-gray-600">${item.description || item.content || ''}</p>
                    ${item.url ? `<a href="${item.url}" class="btn btn-sm btn-primary mt-3">View Details</a>` : ''}
                </div>
            </div>
        `;
    }

    animateResults() {
        const resultItems = this.resultsContainer.querySelectorAll('.result-item');
        resultItems.forEach((item, index) => {
            setTimeout(() => {
                item.classList.add('animate-fade-in-up');
            }, index * 100);
        });
    }

    showError(message) {
        if (this.resultsContainer) {
            this.resultsContainer.innerHTML = `
                <div class="error-message card">
                    <div class="card-body text-center">
                        <div class="text-xl mb-3">⚠️</div>
                        <h4 class="h5 text-gray-700">Search Error</h4>
                        <p class="text-sm text-gray-600">${message}</p>
                        <button class="btn btn-primary mt-3" onclick="location.reload()">
                            Try Again
                        </button>
                    </div>
                </div>
            `;
        }
    }

    clearResults() {
        if (this.resultsContainer) {
            this.resultsContainer.innerHTML = '';
        }
    }
}

// ===== THEME MANAGER =====
class ThemeManager {
    constructor() {
        this.currentTheme = localStorage.getItem('theme') || 'light';
        this.init();
    }

    init() {
        this.applyTheme(this.currentTheme);
        this.setupToggleButton();
    }

    setupToggleButton() {
        const toggleBtn = $('#themeToggle');
        if (toggleBtn) {
            toggleBtn.addEventListener('click', () => {
                this.toggleTheme();
            });
            this.updateToggleButton(toggleBtn);
        }
    }

    toggleTheme() {
        this.currentTheme = this.currentTheme === 'light' ? 'dark' : 'light';
        this.applyTheme(this.currentTheme);
        localStorage.setItem('theme', this.currentTheme);
        
        const toggleBtn = $('#themeToggle');
        if (toggleBtn) {
            this.updateToggleButton(toggleBtn);
        }
    }

    applyTheme(theme) {
        document.documentElement.setAttribute('data-theme', theme);
        
        if (theme === 'dark') {
            document.body.classList.add('dark-mode');
        } else {
            document.body.classList.remove('dark-mode');
        }
    }

    updateToggleButton(btn) {
        btn.textContent = this.currentTheme === 'light' ? '🌙' : '☀️';
        btn.setAttribute('aria-label', `Switch to ${this.currentTheme === 'light' ? 'dark' : 'light'} mode`);
    }
}

// ===== PROGRESSIVE ENHANCEMENT =====
class ProgressiveEnhancement {
    constructor() {
        this.features = new Map();
        this.init();
    }

    init() {
        // Check for feature support
        this.checkSupport();
        
        // Initialize supported features
        this.initializeFeatures();
        
        // Set up intersection observer for animations
        this.setupIntersectionObserver();
    }

    checkSupport() {
        this.features.set('intersectionObserver', 'IntersectionObserver' in window);
        this.features.set('customProperties', CSS.supports('color', 'var(--fake-var)'));
        this.features.set('gridLayout', CSS.supports('display', 'grid'));
        this.features.set('serviceWorker', 'serviceWorker' in navigator);
    }

    initializeFeatures() {
        // Add feature classes to body
        this.features.forEach((supported, feature) => {
            document.body.classList.add(supported ? `supports-${feature}` : `no-${feature}`);
        });
    }

    setupIntersectionObserver() {
        if (!this.features.get('intersectionObserver')) return;

        const observer = new IntersectionObserver((entries) => {
            entries.forEach(entry => {
                if (entry.isIntersecting) {
                    entry.target.classList.add('animate-fade-in-up');
                    observer.unobserve(entry.target);
                }
            });
        }, {
            threshold: 0.1,
            rootMargin: '50px'
        });

        // Observe elements with animation class
        $$('.animate-on-scroll').forEach(el => {
            observer.observe(el);
        });
    }
}

// ===== GLOBAL INITIALIZATION =====
document.addEventListener('DOMContentLoaded', () => {
    // Initialize core systems
    window.toast = new ToastManager();
    window.themeManager = new ThemeManager();
    window.progressiveEnhancement = new ProgressiveEnhancement();
    
    // Initialize search if search input exists
    if ($('#searchInput')) {
        window.searchManager = new EnhancedSearchManager();
    }
    
    // Initialize modals
    $$('[data-modal]').forEach(trigger => {
        const modalId = trigger.getAttribute('data-modal');
        const modal = new Modal(modalId);
        
        trigger.addEventListener('click', (e) => {
            e.preventDefault();
            modal.open();
        });
    });
    
    // Show welcome message
    setTimeout(() => {
        window.toast.info('Welcome to ATRP Research Hub! 🧪', 3000);
    }, 1000);
});

// ===== EXPORT FOR MODULE USAGE =====
if (typeof module !== 'undefined' && module.exports) {
    module.exports = {
        ToastManager,
        Modal,
        EnhancedSearchManager,
        ThemeManager,
        ProgressiveEnhancement
    };
}
