// ElectroBot – Enhanced Dual-Agent AI Advisor (v2)
class EnhancedElectroBot {
    constructor() {
        /* ----- CORE STATE ----- */
        this.products = [];            // full database (70+)
        this.filteredProducts = [];    // currently filtered set
        this.conversationHistory = []; // {sender, content, time}
        this.turn = 1;                 // conversation turn counter
        this.bertAnalysis = null;      // last analysis object

        /* ----- HTML ELEMENTS ----- */
        this.$ = (id) => document.getElementById(id);

        /* ----- INITIALISE ----- */
        document.addEventListener('DOMContentLoaded', () => {
            this.init();
        });
    }

    /* -------------------------------------------------- */
    /*                   INITIALISATION                   */
    /* -------------------------------------------------- */
    async init() {
        await this.loadDatabase();
        this.cacheDom();
        this.bindEvents();
        this.renderInitialUI();
    }

    cacheDom() {
        this.dom = {
            // chat
            chatContainer: this.$('dualChatContainer'),
            typingIndicator: this.$('dualTypingIndicator'),
            messageInput: this.$('messageInput'),
            sendBtn: this.$('sendBtn'),
            charCounter: this.$('charCounter'),
            requirementPrompt: this.$('requirementPrompt'),
            closePrompt: this.$('closePrompt'),
            // conversation context / stats
            currentTopic: this.$('currentTopic'),
            conversationTurn: this.$('conversationTurn'),
            totalDevices: this.$('totalDevices'),
            conversationTurnsStat: this.$('conversationTurns'),
            debateIntensity: this.$('debateIntensity'),
            // BERT
            bertBlock: this.$('bertAnalysis'),
            confidenceScore: this.$('confidenceScore'),
            requirementTags: this.$('requirementTags'),
            techOptimistFocus: this.$('techOptimistFocus'),
            valueGuardFocus: this.$('valueGuardFocus'),
            detectedIntent: this.$('detectedIntent'),
            debateComplexity: this.$('debateComplexity'),
            detectedCategory: this.$('detectedCategory'),
            techOptimistInsight: this.$('techOptimistInsight'),
            valueGuardInsight: this.$('valueGuardInsight'),
            conversationFlow: this.$('conversationFlow'),
            // Product
            productsGrid: this.$('productsGrid'),
            categoryFilter: this.$('categoryFilter'),
            searchInput: this.$('searchInput'),
            sortFilter: this.$('sortFilter'),
            filterIndicators: this.$('filterIndicators'),
            // modal
            clearChatModal: this.$('clearChatModal')
        };
    }

    bindEvents() {
        /* --- Chat Input & Send --- */
        if (this.dom.messageInput) {
            this.dom.messageInput.addEventListener('input', (e) => {
                this.updateCharCounter();
                this.toggleSendButton();
            });
            this.dom.messageInput.addEventListener('keypress', (e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    this.sendMessage();
                }
            });
        }
        if (this.dom.sendBtn) this.dom.sendBtn.addEventListener('click', () => this.sendMessage());

        /* --- Starter Buttons & Quick Actions --- */
        document.body.addEventListener('click', (e) => {
            const target = e.target;
            if (target.classList.contains('starter-btn')) {
                const msg = target.getAttribute('data-message');
                this.prefillAndSend(msg);
            }
            if (target.id === 'askSpecsBtn') this.prefillAndSend('Can you explain the key specifications in simple terms?');
            if (target.id === 'comparePricesBtn') this.prefillAndSend('Compare marketplace prices for the best deals');
            if (target.id === 'prosConsBtn') this.prefillAndSend('List detailed pros and cons for my shortlisted products');
            if (target.id === 'alternativesBtn') this.prefillAndSend('Suggest alternative products in the same budget');
        });

        /* --- Conversation Context Buttons --- */
        const clearBtn = this.$('clearChatBtn');
        if (clearBtn) clearBtn.addEventListener('click', () => this.showClearModal());
        const exportBtn = this.$('exportChatBtn');
        if (exportBtn) exportBtn.addEventListener('click', () => this.exportChat());
        const newConvBtn = this.$('newConversationBtn');
        if (newConvBtn) newConvBtn.addEventListener('click', () => this.resetConversation('New conversation started'));

        /* --- Clear Modal --- */
        if (this.$('closeClearModal')) this.$('closeClearModal').addEventListener('click', () => this.hideClearModal());
        if (this.$('cancelClear')) this.$('cancelClear').addEventListener('click', () => this.hideClearModal());
        if (this.$('confirmClear')) this.$('confirmClear').addEventListener('click', () => {
            this.resetConversation('Chat cleared');
            this.hideClearModal();
        });

        /* Requirement prompt close */
        if (this.dom.closePrompt) this.dom.closePrompt.addEventListener('click', () => this.dom.requirementPrompt.classList.remove('show'));

        /* Product filters */
        if (this.dom.categoryFilter) this.dom.categoryFilter.addEventListener('change', (e) => this.applyFilters());
        if (this.dom.searchInput) this.dom.searchInput.addEventListener('input', () => this.applyFilters());
        if (this.dom.sortFilter)   this.dom.sortFilter.addEventListener('change', () => this.applyFilters());
    }

    /* -------------------------------------------------- */
    /*                 DATABASE & PRODUCTS                */
    /* -------------------------------------------------- */
    async loadDatabase() {
        // Attempt remote JSON (same link as earlier) else fallback
        const url = 'https://ppl-ai-code-interpreter-files.s3.amazonaws.com/web/direct-files/b82e49c2bdee3ac8e4dc9cf293c70988/4c54ce46-1a2c-47d6-9095-e272c7865061/77b07ab0.json';
        try {
            const res = await fetch(url);
            if (!res.ok) throw new Error('network');
            this.products = await res.json();
        } catch {
            // fallback minimal (the original fallback list is inlined below for brevity)
            this.products = window.FALLBACK_DATA || [];
        }
        this.filteredProducts = [...this.products];
        if (this.dom.totalDevices) this.dom.totalDevices.textContent = this.products.length.toString();
    }

    /* -------------------------------------------------- */
    /*                  CHAT FUNCTIONALITY                */
    /* -------------------------------------------------- */
    updateCharCounter() {
        if (!this.dom.charCounter) return;
        const len = this.dom.messageInput.value.length;
        this.dom.charCounter.textContent = len.toString();
    }

    toggleSendButton() {
        if (!this.dom.sendBtn) return;
        this.dom.sendBtn.disabled = this.dom.messageInput.value.trim().length === 0;
    }

    prefillAndSend(text) {
        if (!this.dom.messageInput) return;
        this.dom.messageInput.value = text;
        this.updateCharCounter();
        this.toggleSendButton();
        this.sendMessage();
    }

    sendMessage() {
        const message = this.dom.messageInput.value.trim();
        if (!message) return;
        // Hide prompt on first send
        if (this.dom.requirementPrompt) this.dom.requirementPrompt.classList.remove('show');

        this.addMessage('user', 'You', '<i class="fas fa-user"></i>', message);
        this.dom.messageInput.value = '';
        this.updateCharCounter();
        this.toggleSendButton();

        // update stats / turn
        this.conversationHistory.push({ sender: 'user', content: message, time: new Date().toISOString() });
        this.turn++;
        this.dom.conversationTurn.textContent = this.turn.toString();
        if (this.dom.conversationTurnsStat) this.dom.conversationTurnsStat.textContent = (this.turn - 1).toString();

        // show typing indicator and simulate agent responses
        this.showTyping();
        setTimeout(() => {
            this.hideTyping();
            // perform BERT analysis & agent responses (simulate)
            this.bertAnalysis = this.simulateBert(message);
            this.renderBert(this.bertAnalysis);
            this.generateAgentReplies(message, this.bertAnalysis);
            this.updateDebateIntensity();
        }, 1800);
    }

    addMessage(type, name, avatarHTML, body) {
        const wrapper = document.createElement('div');
        wrapper.className = `agent-message ${type === 'user' ? 'user-message' : type}`;
        const time = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
        wrapper.innerHTML = `
            <div class="agent-message-avatar">${avatarHTML}</div>
            <div class="agent-message-content">
                <div class="message-header">
                    <span class="agent-name">${name}</span>
                    <span class="message-time">${time}</span>
                </div>
                <div class="message-body">${body}</div>
            </div>`;
        this.dom.chatContainer.appendChild(wrapper);
        this.dom.chatContainer.scrollTop = this.dom.chatContainer.scrollHeight;
    }

    showTyping() {
        if (this.dom.typingIndicator) this.dom.typingIndicator.classList.remove('hidden');
        this.dom.chatContainer.scrollTop = this.dom.chatContainer.scrollHeight;
    }
    hideTyping() {
        if (this.dom.typingIndicator) this.dom.typingIndicator.classList.add('hidden');
    }

    /* -------------------------------------------------- */
    /*             SIMULATED BERT ANALYSIS                */
    /* -------------------------------------------------- */
    simulateBert(message) {
        const lower = message.toLowerCase();
        const analysis = {
            confidence: Math.random() * 0.2 + 0.8, // 0.8-1.0
            intent: 'information',
            complexity: 'Medium',
            requirements: {},
            techFocus: ['Innovation'],
            valueFocus: ['Value']
        };
        if (lower.includes('buy') || lower.includes('purchase')) analysis.intent = 'buy';
        if (lower.includes('compare') || lower.includes('vs')) analysis.intent = 'compare';
        if (lower.includes('debate')) analysis.intent = 'debate';
        // simple category detection
        if (lower.includes('phone')) analysis.requirements.category = { value: 'Smartphones', confidence: 0.95 };
        else if (lower.includes('laptop')) analysis.requirements.category = { value: 'Laptops', confidence: 0.93 };
        else analysis.requirements.category = { value: 'All', confidence: 0.6 };
        // budget regex
        const m = message.match(/(\d{2,})\s?k/);
        if (m) analysis.requirements.budget = { value: parseInt(m[1]) * 1000, confidence: 0.9 };
        return analysis;
    }

    renderBert(analysis) {
        if (!this.dom.bertBlock) return;
        this.dom.bertBlock.classList.remove('hidden');
        if (this.dom.confidenceScore) this.dom.confidenceScore.textContent = Math.round(analysis.confidence * 100) + '%';
        if (this.dom.debateComplexity) this.dom.debateComplexity.textContent = analysis.complexity;
        if (this.dom.detectedIntent) this.dom.detectedIntent.textContent = analysis.intent;
        // tags
        if (this.dom.requirementTags) {
            this.dom.requirementTags.innerHTML = '';
            Object.entries(analysis.requirements).forEach(([k, v]) => {
                const span = document.createElement('span');
                span.className = 'requirement-tag';
                span.textContent = `${k}: ${v.value}`;
                span.dataset.confidence = Math.round(v.confidence * 100) + '%';
                this.dom.requirementTags.appendChild(span);
            });
        }
        if (this.dom.detectedCategory) this.dom.detectedCategory.textContent = analysis.requirements.category?.value || 'All';
        this.dom.conversationFlow.textContent = 'Active';
    }

    /* -------------------------------------------------- */
    /*             AGENT REPLY ( SIMULATED )              */
    /* -------------------------------------------------- */
    generateAgentReplies(message, analysis) {
        // TechOptimist
        const techReply = `<h4>Absolutely amazing! Here's a premium perspective 🚀</h4><p>I recommend exploring flagship options that excel in performance and future-proofing.</p>`;
        this.addMessage('tech-optimist', 'TechOptimist', '🚀', techReply);
        this.conversationHistory.push({ sender: 'tech', content: techReply, time: new Date().toISOString() });

        // ValueGuard
        const valueReply = `<h4>Hold on there! Let's be realistic… 🛡️</h4><p>You can save a lot by considering mid-range alternatives that deliver 90% of flagship experience at half the price.</p>`;
        this.addMessage('value-guard', 'ValueGuard', '🛡️', valueReply);
        this.conversationHistory.push({ sender: 'value', content: valueReply, time: new Date().toISOString() });
    }

    /* -------------------------------------------------- */
    /*                DEBATE INTENSITY BAR                */
    /* -------------------------------------------------- */
    updateDebateIntensity() {
        const pct = Math.min((this.conversationHistory.length / 12) * 100, 100);
        if (this.dom.debateIntensity) this.dom.debateIntensity.style.setProperty('--_w', pct + '%');
        if (this.dom.debateIntensity) this.dom.debateIntensity.style.width = pct + '%';
    }

    /* -------------------------------------------------- */
    /*              CLEAR / RESET / EXPORT                */
    /* -------------------------------------------------- */
    showClearModal() {
        if (this.dom.clearChatModal) this.dom.clearChatModal.classList.remove('hidden');
    }
    hideClearModal() {
        if (this.dom.clearChatModal) this.dom.clearChatModal.classList.add('hidden');
    }

    resetConversation(topicText) {
        // remove all dynamic messages
        const msgs = this.dom.chatContainer.querySelectorAll('.agent-message');
        msgs.forEach(m => m.remove());
        // reset counters & state
        this.conversationHistory = [];
        this.turn = 1;
        this.dom.conversationTurn.textContent = '1';
        if (this.dom.conversationTurnsStat) this.dom.conversationTurnsStat.textContent = '0';
        // hide bert
        if (this.dom.bertBlock) this.dom.bertBlock.classList.add('hidden');
        // show prompt again
        if (this.dom.requirementPrompt) this.dom.requirementPrompt.classList.add('show');
        // update topic
        this.dom.currentTopic.textContent = topicText;
    }

    exportChat() {
        if (!this.conversationHistory.length) { alert('No chat to export yet!'); return; }
        const blob = new Blob([JSON.stringify(this.conversationHistory, null, 2)], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `ElectroBotChat_${new Date().toISOString().split('T')[0]}.json`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
    }

    /* -------------------------------------------------- */
    /*                   PRODUCT FILTERS                  */
    /* -------------------------------------------------- */
    applyFilters() {
        let data = [...this.products];

        const category = this.dom.categoryFilter?.value || 'all';
        if (category !== 'all') data = data.filter(p => p.category === category);

        const q = this.dom.searchInput?.value.trim().toLowerCase();
        if (q) data = data.filter(p => p.name.toLowerCase().includes(q) || p.brand.toLowerCase().includes(q));

        // sort
        const sort = this.dom.sortFilter?.value || 'name';
        data.sort((a,b) => {
            if (sort === 'name') return a.name.localeCompare(b.name);
            if (sort === 'price_low') return (a.amazon_price||999999) - (b.amazon_price||999999);
            if (sort === 'price_high') return (b.amazon_price||0) - (a.amazon_price||0);
            if (sort === 'rating') return (b.amazon_rating||0) - (a.amazon_rating||0);
            return 0;
        });

        this.filteredProducts = data;
        this.renderProductGrid();
        this.renderFilterIndicators(category, q);
    }

    renderProductGrid() {
        if (!this.dom.productsGrid) return;
        this.dom.productsGrid.innerHTML = '';
        if (!this.filteredProducts.length) {
            this.dom.productsGrid.innerHTML = '<div class="loading-state"><i class="fas fa-search"></i><p>No products match your criteria</p></div>';
            return;
        }
        this.filteredProducts.slice(0,20).forEach(p => {
            const div = document.createElement('div');
            div.className = 'product-card';
            div.innerHTML = `<h4>${p.name}</h4><p>${p.brand}</p><p>₹${(p.amazon_price||'--').toLocaleString()}</p>`;
            this.dom.productsGrid.appendChild(div);
        });
    }

    renderFilterIndicators(category, query) {
        if (!this.dom.filterIndicators) return;
        this.dom.filterIndicators.innerHTML = '';
        if (category !== 'all') this.addFilterPill(`Category: ${category}`);
        if (query) this.addFilterPill(`Search: ${query}`);
    }

    addFilterPill(text) {
        const span = document.createElement('span');
        span.className = 'filter-indicator';
        span.innerHTML = `${text} <i class="fas fa-times"></i>`;
        this.dom.filterIndicators.appendChild(span);
    }

    /* -------------------------------------------------- */
    /*                  INITIAL RENDER                    */
    /* -------------------------------------------------- */
    renderInitialUI() {
        // requirement prompt visible
        if (this.dom.requirementPrompt) this.dom.requirementPrompt.classList.add('show');
        this.applyFilters();
    }
}

// Fallback minimal data (short) – In real deployment this variable will be replaced by full dataset
window.FALLBACK_DATA = [
  {"product_id":"S001","name":"iPhone 15 Pro Max","category":"Smartphones","brand":"Apple","amazon_price":159900,"amazon_rating":4.6},
  {"product_id":"S002","name":"Samsung Galaxy S24 Ultra","category":"Smartphones","brand":"Samsung","amazon_price":129999,"amazon_rating":4.4},
  {"product_id":"L001","name":"MacBook Pro 16 M3","category":"Laptops","brand":"Apple","amazon_price":249900,"amazon_rating":4.7}
];

// Kick-off
new EnhancedElectroBot();