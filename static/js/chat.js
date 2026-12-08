/**
 * Chat Page — Ancient Civilization & Archaeology Assistant
 */

(function () {
    'use strict';

    var messagesContainer = document.getElementById('chatMessages');
    var messageInput = document.getElementById('messageInput');
    var sendBtn = document.getElementById('sendBtn');
    var clearBtn = document.getElementById('clearChatBtn');
    var typingIndicator = document.getElementById('typingIndicator');
    var welcomeBlock = document.getElementById('welcomeBlock');
    var sidebar = document.getElementById('chatSidebar');
    var sidebarOverlay = document.getElementById('sidebarOverlay');
    var sidebarToggle = document.getElementById('sidebarToggle');

    if (!messagesContainer || !messageInput || !sendBtn) return;

    var isSending = false;

    // Markdown renderer for bot responses
    if (typeof marked !== 'undefined') {
        marked.setOptions({
            breaks: true,
            gfm: true,
            headerIds: false,
            mangle: false
        });
    }

    function renderMarkdown(text) {
        if (!text) return '';
        if (typeof marked === 'undefined') return escapeHtml(text);

        var raw = marked.parse(text);
        raw = raw.replace(/<table>/g, '<div class="table-responsive-wrap"><table>')
                 .replace(/<\/table>/g, '</table></div>');

        if (typeof DOMPurify !== 'undefined') {
            return DOMPurify.sanitize(raw, {
                ADD_ATTR: ['target'],
                ALLOWED_TAGS: [
                    'p', 'br', 'strong', 'em', 'b', 'i', 'u', 's', 'del',
                    'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
                    'ul', 'ol', 'li',
                    'blockquote', 'pre', 'code', 'hr',
                    'table', 'thead', 'tbody', 'tr', 'th', 'td',
                    'a', 'span', 'div'
                ]
            });
        }
        return raw;
    }

    function escapeHtml(text) {
        var div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    function setBubbleContent(bubble, role, text) {
        if (role === 'bot') {
            bubble.classList.add('markdown-body');
            bubble.innerHTML = renderMarkdown(text);
        } else {
            bubble.textContent = text;
        }
    }

    function renderExistingMarkdown() {
        document.querySelectorAll('.message.bot .message-bubble').forEach(function (bubble) {
            if (bubble.dataset.rendered === 'true') return;
            var raw = bubble.textContent;
            bubble.innerHTML = renderMarkdown(raw);
            bubble.dataset.rendered = 'true';
        });
    }

    function getCurrentTime() {
        return new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    }

    function scrollToBottom() {
        messagesContainer.scrollTop = messagesContainer.scrollHeight;
    }

    function hideWelcome() {
        if (welcomeBlock) {
            welcomeBlock.style.display = 'none';
        }
    }

    function showTyping() {
        if (typingIndicator) {
            typingIndicator.style.display = 'flex';
            scrollToBottom();
        }
    }

    function hideTyping() {
        if (typingIndicator) {
            typingIndicator.style.display = 'none';
        }
    }

    function createMessageElement(role, text) {
        var isUser = role === 'user';
        var wrapper = document.createElement('div');
        wrapper.className = 'message ' + (isUser ? 'user' : 'bot');

        var avatar = document.createElement('div');
        avatar.className = 'message-avatar';
        avatar.innerHTML = isUser
            ? '<i class="fas fa-user"></i>'
            : '<i class="fas fa-landmark"></i>';

        var content = document.createElement('div');
        content.className = 'message-content';

        var bubble = document.createElement('div');
        bubble.className = 'message-bubble';
        setBubbleContent(bubble, role, text);
        if (role === 'bot') {
            bubble.dataset.rendered = 'true';
        }

        var time = document.createElement('div');
        time.className = 'message-time';
        time.textContent = getCurrentTime();

        content.appendChild(bubble);
        content.appendChild(time);
        wrapper.appendChild(avatar);
        wrapper.appendChild(content);

        return wrapper;
    }

    function appendMessage(role, text) {
        hideWelcome();
        var el = createMessageElement(role, text);
        messagesContainer.insertBefore(el, typingIndicator);
        scrollToBottom();
    }

    function setSending(state) {
        isSending = state;
        sendBtn.disabled = state;
        messageInput.disabled = state;
    }

    async function sendMessage(text) {
        var trimmed = text.trim();
        if (!trimmed || isSending) return;

        appendMessage('user', trimmed);
        messageInput.value = '';
        messageInput.style.height = 'auto';

        setSending(true);
        showTyping();

        try {
            var response = await fetch('/send_message', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ message: trimmed })
            });

            var data = await response.json();
            hideTyping();

            if (data.success) {
                appendMessage('bot', data.answer);
            } else {
                appendMessage('bot', data.message || 'Something went wrong. Please try again.');
            }
        } catch (err) {
            hideTyping();
            appendMessage('bot', 'Unable to reach the server. Please check your connection and try again.');
        } finally {
            setSending(false);
            messageInput.focus();
        }
    }

    function handleSend() {
        sendMessage(messageInput.value);
    }

    // Send button
    sendBtn.addEventListener('click', handleSend);

    // Enter to send, Shift+Enter for newline
    messageInput.addEventListener('keydown', function (e) {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            handleSend();
        }
    });

    // Auto-resize textarea
    messageInput.addEventListener('input', function () {
        this.style.height = 'auto';
        this.style.height = Math.min(this.scrollHeight, 150) + 'px';
    });

    // Clear chat
    if (clearBtn) {
        clearBtn.addEventListener('click', function () {
            if (confirm('Clear all chat messages? This cannot be undone.')) {
                window.location.href = '/clear_chat';
            }
        });
    }

    // Sidebar toggle (mobile)
    function toggleSidebar() {
        sidebar.classList.toggle('open');
        sidebarOverlay.classList.toggle('open');
    }

    if (sidebarToggle) {
        sidebarToggle.addEventListener('click', toggleSidebar);
    }

    if (sidebarOverlay) {
        sidebarOverlay.addEventListener('click', toggleSidebar);
    }

    // Suggestion chips
    document.querySelectorAll('.suggestion-chip').forEach(function (chip) {
        chip.addEventListener('click', function () {
            sendMessage(this.dataset.question || this.textContent);
        });
    });

    // Sidebar topic prompts
    document.querySelectorAll('.sidebar-topic').forEach(function (topic) {
        topic.addEventListener('click', function () {
            if (window.innerWidth < 992) toggleSidebar();
            sendMessage(this.dataset.question || this.textContent.trim());
        });
    });

    // Render markdown in server-loaded history
    renderExistingMarkdown();

    // Initial scroll if history exists
    scrollToBottom();
})();
