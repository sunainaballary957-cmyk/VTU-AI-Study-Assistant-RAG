document.addEventListener("DOMContentLoaded", () => {
    // DOM Elements
    const dropzone = document.getElementById("dropzone");
    const fileInput = document.getElementById("file-input");
    const uploadBtn = document.getElementById("upload-btn");
    const fileListContainer = document.getElementById("file-list-container");
    const fileList = document.getElementById("file-list");
    const chatForm = document.getElementById("chat-form");
    const chatInput = document.getElementById("chat-input");
    const chatMessages = document.getElementById("chat-messages");
    const chatStatus = document.getElementById("chat-status");
    const clearChatBtn = document.getElementById("clear-chat-btn");
    const menuToggle = document.getElementById("menu-toggle");
    const navMenu = document.getElementById("nav-menu");

    // Study Tools Elements
    const toolTopicInput = document.getElementById("tool-topic-input");
    const toolOutputPanel = document.getElementById("tool-output-panel");
    const toolOutputTitle = document.getElementById("tool-output-title");
    const toolOutputBody = document.getElementById("tool-output-body");
    const toolOutputCitations = document.getElementById("tool-output-citations");
    const exportPdfBtn = document.getElementById("export-pdf-btn");
    const closeToolPanelBtn = document.getElementById("close-tool-panel-btn");

    let selectedFiles = [];

    // Mobile Navigation Menu Toggle
    menuToggle.addEventListener("click", () => {
        navMenu.classList.toggle("active");
        const icon = menuToggle.querySelector("i");
        if (navMenu.classList.contains("active")) {
            icon.classList.replace("fa-bars", "fa-xmark");
        } else {
            icon.classList.replace("fa-xmark", "fa-bars");
        }
    });

    // Close menu when link is clicked
    document.querySelectorAll(".nav-link").forEach(link => {
        link.addEventListener("click", () => {
            navMenu.classList.remove("active");
            menuToggle.querySelector("i").classList.replace("fa-xmark", "fa-bars");
            
            // Manage active link states
            document.querySelectorAll(".nav-link").forEach(l => l.classList.remove("active"));
            link.classList.add("active");
        });
    });

    // Drag and Drop Events
    ["dragenter", "dragover"].forEach(eventName => {
        dropzone.addEventListener(eventName, (e) => {
            e.preventDefault();
            e.stopPropagation();
            dropzone.classList.add("dragover");
        }, false);
    });

    ["dragleave", "drop"].forEach(eventName => {
        dropzone.addEventListener(eventName, (e) => {
            e.preventDefault();
            e.stopPropagation();
            dropzone.classList.remove("dragover");
        }, false);
    });

    dropzone.addEventListener("drop", (e) => {
        const dt = e.dataTransfer;
        const files = dt.files;
        handleFiles(files);
    });

    fileInput.addEventListener("change", (e) => {
        handleFiles(e.target.files);
    });

    function handleFiles(files) {
        const newFiles = Array.from(files).filter(file => {
            if (file.type !== "application/pdf" && !file.name.endsWith(".pdf")) {
                alert(`"${file.name}" is not a PDF file. Please upload PDF files only.`);
                return false;
            }
            if (file.size > 10 * 1024 * 1024) { // 10MB limit
                alert(`"${file.name}" exceeds the 10MB size limit.`);
                return false;
            }
            return true;
        });

        // Add to selected files without duplicates
        newFiles.forEach(file => {
            if (!selectedFiles.some(f => f.name === file.name)) {
                selectedFiles.push(file);
            }
        });

        updateFileUI();
    }

    function updateFileUI() {
        fileList.innerHTML = "";
        
        if (selectedFiles.length > 0) {
            fileListContainer.style.display = "block";
            uploadBtn.removeAttribute("disabled");
            
            selectedFiles.forEach((file, index) => {
                const sizeMB = (file.size / (1024 * 1024)).toFixed(2);
                
                const fileItem = document.createElement("div");
                fileItem.className = "file-item";
                fileItem.innerHTML = `
                    <i class="fa-solid fa-file-pdf file-item-icon"></i>
                    <div class="file-item-details">
                        <div class="file-item-name" title="${file.name}">${file.name}</div>
                        <div class="file-item-size">${sizeMB} MB</div>
                    </div>
                    <button class="file-item-remove" data-index="${index}" aria-label="Remove file">
                        <i class="fa-solid fa-xmark"></i>
                    </button>
                `;
                fileList.appendChild(fileItem);
            });

            // Bind remove events
            document.querySelectorAll(".file-item-remove").forEach(btn => {
                btn.addEventListener("click", (e) => {
                    const idx = parseInt(btn.getAttribute("data-index"));
                    selectedFiles.splice(idx, 1);
                    updateFileUI();
                });
            });
        } else {
            fileListContainer.style.display = "none";
            uploadBtn.setAttribute("disabled", "true");
        }
    }

    // Process & Upload PDFs
    uploadBtn.addEventListener("click", async () => {
        if (selectedFiles.length === 0) return;

        uploadBtn.setAttribute("disabled", "true");
        uploadBtn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> <span>Uploading & Processing...</span>`;
        chatStatus.textContent = "Processing documents...";

        const formData = new FormData();
        selectedFiles.forEach(file => {
            formData.append("files", file);
        });

        try {
            const response = await fetch("/api/upload", {
                method: "POST",
                body: formData
            });

            const result = await response.json();

            if (response.ok && result.success) {
                chatStatus.textContent = `Active Source: ${result.files.length} document(s) loaded`;
                appendSystemMessage(`Successfully processed ${result.files.length} document(s). Total chunks generated: ${result.total_chunks}. You can now start asking questions!`);
                // Clear selected files queue
                selectedFiles = [];
                updateFileUI();
            } else {
                throw new Error(result.error || "Failed to process files");
            }
        } catch (error) {
            console.error("Upload error:", error);
            chatStatus.textContent = "Processing failed";
            alert(`Error processing files: ${error.message}`);
            // Reset upload button
            uploadBtn.removeAttribute("disabled");
            uploadBtn.innerHTML = `<i class="fa-solid fa-upload"></i> <span>Process Documents</span>`;
        }
    });

    // Chat handling
    chatForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const query = chatInput.value.trim();
        if (!query) return;

        // Append user message
        appendUserMessage(query);
        chatInput.value = "";

        // Append loading indicator
        const loadingId = appendLoadingIndicator();
        chatStatus.textContent = "AI is thinking...";

        try {
            const response = await fetch("/ask", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({ question: query })
            });

            const result = await response.json();
            removeLoadingIndicator(loadingId);

            if (response.ok && !result.error) {
                appendAIMessage(result.answer, result.sources);
                chatStatus.textContent = "Ready";
            } else {
                throw new Error(result.error || "Failed to get AI response");
            }
        } catch (error) {
            console.error("Chat error:", error);
            removeLoadingIndicator(loadingId);
            appendAIMessage(`Sorry, I encountered an error answering your question: ${error.message}`);
            chatStatus.textContent = "Ready";
        }
    });

    clearChatBtn.addEventListener("click", () => {
        if (confirm("Are you sure you want to clear chat history?")) {
            // Keep only the first system message
            const firstMessage = chatMessages.firstElementChild;
            chatMessages.innerHTML = "";
            if (firstMessage) {
                chatMessages.appendChild(firstMessage);
            }
        }
    });

    // Study Tools Button Actions
    document.querySelectorAll(".tool-card").forEach(card => {
        const btn = card.querySelector(".generate-tool-btn");
        const type = card.getAttribute("data-type");
        const title = card.querySelector("h3").innerText;

        btn.addEventListener("click", async () => {
            const queryTopic = toolTopicInput.value.trim();
            
            // Set loading state on button
            const originalBtnHTML = btn.innerHTML;
            btn.setAttribute("disabled", "true");
            btn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Generating...`;
            
            toolOutputPanel.style.display = "none";

            try {
                const response = await fetch("/api/generate-study-aid", {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify({ type: type, query: queryTopic })
                });

                const result = await response.json();

                if (response.ok && result.success) {
                    toolOutputTitle.innerText = `${title} ${queryTopic ? ` - "${queryTopic}"` : ""}`;
                    toolOutputBody.innerHTML = formatMarkdown(result.answer);
                    
                    // Render citations
                    toolOutputCitations.innerHTML = "<h4>Sources used for generation:</h4>";
                    if (result.sources && result.sources.length > 0) {
                        const citContainer = document.createElement("div");
                        citContainer.className = "citations-container";
                        result.sources.forEach(c => {
                            citContainer.innerHTML += `
                                <div class="citation-block">
                                    <i class="fa-solid fa-bookmark"></i>
                                    <span>Page ${c.page_number} (${c.filename})</span>
                                </div>
                            `;
                        });
                        toolOutputCitations.appendChild(citContainer);
                    } else {
                        toolOutputCitations.innerHTML += `<p style="font-size: 0.85rem; color: var(--text-secondary);">No active sources. Please upload documents first.</p>`;
                    }

                    toolOutputPanel.style.display = "block";
                    toolOutputPanel.scrollIntoView({ behavior: "smooth" });
                } else {
                    throw new Error(result.error || "Generation error");
                }
            } catch (error) {
                console.error("Study aid error:", error);
                alert(`Failed to generate study guide: ${error.message}`);
            } finally {
                // Restore button state
                btn.removeAttribute("disabled");
                btn.innerHTML = originalBtnHTML;
            }
        });
    });

    closeToolPanelBtn.addEventListener("click", () => {
        toolOutputPanel.style.display = "none";
    });

    exportPdfBtn.addEventListener("click", () => {
        // Trigger print utility
        window.print();
    });

    // Helper functions to append message bubbles
    function appendUserMessage(text) {
        const messageDiv = document.createElement("div");
        messageDiv.className = "message user-message";
        messageDiv.innerHTML = `
            <div class="message-avatar">
                <i class="fa-solid fa-user"></i>
            </div>
            <div class="message-content-wrapper">
                <div class="message-sender">You</div>
                <div class="message-text">${escapeHTML(text)}</div>
            </div>
        `;
        chatMessages.appendChild(messageDiv);
        scrollToBottom();
    }

    function appendSystemMessage(text) {
        const messageDiv = document.createElement("div");
        messageDiv.className = "message system-message";
        messageDiv.innerHTML = `
            <div class="message-avatar">
                <i class="fa-solid fa-info"></i>
            </div>
            <div class="message-content-wrapper">
                <div class="message-sender">System</div>
                <div class="message-text" style="font-style: italic;">${escapeHTML(text)}</div>
            </div>
        `;
        chatMessages.appendChild(messageDiv);
        scrollToBottom();
    }

    function appendAIMessage(text, sources = []) {
        const messageDiv = document.createElement("div");
        messageDiv.className = "message system-message";
        
        let citationHTML = "";
        if (sources && sources.length > 0) {
            citationHTML = `<div class="citations-container">`;
            sources.forEach(c => {
                citationHTML += `
                    <div class="citation-block">
                        <i class="fa-solid fa-bookmark"></i>
                        <span>Page ${c.page_number} (${c.filename})</span>
                    </div>
                `;
            });
            citationHTML += `</div>`;
        }

        const formattedText = formatMarkdown(text);

        messageDiv.innerHTML = `
            <div class="message-avatar">
                <i class="fa-solid fa-robot"></i>
            </div>
            <div class="message-content-wrapper">
                <div class="message-sender">VTU AI Assistant</div>
                <div class="message-text">
                    ${formattedText}
                    ${citationHTML}
                </div>
            </div>
        `;
        chatMessages.appendChild(messageDiv);
        scrollToBottom();
    }

    function appendLoadingIndicator() {
        const loadingId = "loader_" + Date.now();
        const loadingDiv = document.createElement("div");
        loadingDiv.className = "message system-message";
        loadingDiv.id = loadingId;
        loadingDiv.innerHTML = `
            <div class="message-avatar">
                <i class="fa-solid fa-robot"></i>
            </div>
            <div class="message-content-wrapper">
                <div class="message-sender">VTU AI Assistant</div>
                <div class="message-text" style="display: flex; align-items: center; gap: 0.5rem;">
                    <i class="fa-solid fa-spinner fa-spin"></i> Analyzing sources...
                </div>
            </div>
        `;
        chatMessages.appendChild(loadingDiv);
        scrollToBottom();
        return loadingId;
    }

    function removeLoadingIndicator(id) {
        const loader = document.getElementById(id);
        if (loader) {
            loader.remove();
        }
    }

    function scrollToBottom() {
        chatMessages.scrollTop = chatMessages.scrollHeight;
    }

    function escapeHTML(str) {
        return str
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    }

    // Simplistic Markdown formatter for presentation
    function formatMarkdown(markdownText) {
        let escaped = escapeHTML(markdownText);
        
        // Headers
        escaped = escaped.replace(/^### (.*?)$/gm, '<h3>$1</h3>');
        escaped = escaped.replace(/^## (.*?)$/gm, '<h2>$1</h2>');
        escaped = escaped.replace(/^# (.*?)$/gm, '<h1>$1</h1>');
        
        // Bold
        escaped = escaped.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
        
        // Bullet points
        escaped = escaped.replace(/^\- (.*?)$/gm, '<li>$1</li>');
        // Wrap contiguous list items in <ul>
        escaped = escaped.replace(/(<li>.*?<\/li>)+/gs, '<ul>$&</ul>');
        
        // Double breaks into paragraphs
        escaped = escaped.replace(/\n\n/g, '</p><p>');
        
        // Single breaks into br
        escaped = escaped.replace(/\n/g, '<br>');
        
        // Return wrapped paragraph
        return `<p>${escaped}</p>`.replace(/<p>\s*<\/p>/g, '');
    }
});
