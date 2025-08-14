class LifeCoachApp {
    constructor() {
        this.chatMessages = document.getElementById('chatMessages');
        this.chatForm = document.getElementById('chatForm');
        this.messageInput = document.getElementById('messageInput');
        this.sendBtn = document.getElementById('sendBtn');
        this.clearBtn = document.getElementById('clearBtn');
        this.taskList = document.getElementById('taskList');
        this.currentDate = document.getElementById('currentDate');
        this.loadingModal = new bootstrap.Modal(document.getElementById('loadingModal'));
        
        this.init();
    }
    
    init() {
        // Set current date
        this.updateCurrentDate();
        
        // Event listeners
        this.chatForm.addEventListener('submit', (e) => this.handleSendMessage(e));
        this.clearBtn.addEventListener('click', () => this.handleClearSession());
        
        // Load initial tasks
        this.loadTasks();
        
        // Focus input
        this.messageInput.focus();
    }
    
    updateCurrentDate() {
        const now = new Date();
        const options = { 
            weekday: 'long', 
            year: 'numeric', 
            month: 'long', 
            day: 'numeric' 
        };
        this.currentDate.textContent = now.toLocaleDateString('en-US', options);
    }
    
    async handleSendMessage(e) {
        e.preventDefault();
        
        const message = this.messageInput.value.trim();
        if (!message) return;
        
        // Add user message to chat
        this.addMessage(message, 'user');
        this.messageInput.value = '';
        
        // Show loading state
        this.showLoading(true);
        this.showTypingIndicator();
        
        try {
            const response = await fetch('/api/chat', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ message })
            });
            
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            
            const data = await response.json();
            
            if (data.error) {
                throw new Error(data.error);
            }
            
            // Remove typing indicator
            this.removeTypingIndicator();
            
            // Add assistant response
            this.addMessage(data.response, 'assistant');
            
            // Handle completed tasks with animation
            if (data.completed_tasks && data.completed_tasks.length > 0) {
                this.animateCompletedTasks(data.completed_tasks);
            }
            
            // Update tasks
            this.updateTaskList(data.tasks);
            
        } catch (error) {
            console.error('Error sending message:', error);
            this.removeTypingIndicator();
            this.addMessage('Sorry, I encountered an error. Please try again.', 'assistant', true);
        } finally {
            this.showLoading(false);
            this.messageInput.focus();
        }
    }
    
    async handleClearSession() {
        if (!confirm('Are you sure you want to start a new session? This will clear your current conversation and tasks.')) {
            return;
        }
        
        try {
            const response = await fetch('/api/clear', {
                method: 'POST'
            });
            
            if (response.ok) {
                // Clear chat messages (keep initial greeting)
                this.chatMessages.innerHTML = `
                    <div class="message assistant-message">
                        <div class="message-avatar">
                            <i class="fas fa-robot"></i>
                        </div>
                        <div class="message-content">
                            <div class="message-bubble">
                                Hello! I'm your AI Life Coach. I'm here to help you with your daily check-ins, track your tasks, and organize your schedule intelligently. 
                                <br><br>
                                How has your day been? Have you completed any tasks that we can check off your list?
                            </div>
                            <div class="message-time">
                                <small class="text-muted">Now</small>
                            </div>
                        </div>
                    </div>
                `;
                
                // Clear tasks
                this.showEmptyTaskState();
                
                // Focus input
                this.messageInput.focus();
            }
        } catch (error) {
            console.error('Error clearing session:', error);
            alert('Failed to clear session. Please try again.');
        }
    }
    
    addMessage(content, sender, isError = false) {
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${sender}-message`;
        
        const now = new Date();
        const timeString = now.toLocaleTimeString('en-US', { 
            hour: '2-digit', 
            minute: '2-digit' 
        });
        
        const avatarIcon = sender === 'user' ? 'fas fa-user' : 'fas fa-robot';
        
        messageDiv.innerHTML = `
            <div class="message-avatar">
                <i class="${avatarIcon}"></i>
            </div>
            <div class="message-content">
                <div class="message-bubble ${isError ? 'bg-danger text-white' : ''}">
                    ${content.replace(/\n/g, '<br>')}
                </div>
                <div class="message-time">
                    <small class="text-muted">${timeString}</small>
                </div>
            </div>
        `;
        
        this.chatMessages.appendChild(messageDiv);
        this.scrollToBottom();
    }
    
    showTypingIndicator() {
        const typingDiv = document.createElement('div');
        typingDiv.className = 'message assistant-message typing-indicator-message';
        typingDiv.innerHTML = `
            <div class="message-avatar">
                <i class="fas fa-robot"></i>
            </div>
            <div class="message-content">
                <div class="typing-indicator">
                    <span>AI Life Coach is thinking</span>
                    <div class="typing-dots">
                        <span></span>
                        <span></span>
                        <span></span>
                    </div>
                </div>
            </div>
        `;
        
        this.chatMessages.appendChild(typingDiv);
        this.scrollToBottom();
    }
    
    removeTypingIndicator() {
        const typingIndicator = this.chatMessages.querySelector('.typing-indicator-message');
        if (typingIndicator) {
            typingIndicator.remove();
        }
    }
    
    showLoading(show) {
        if (show) {
            this.sendBtn.disabled = true;
            this.sendBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i>';
            this.messageInput.disabled = true;
        } else {
            this.sendBtn.disabled = false;
            this.sendBtn.innerHTML = '<i class="fas fa-paper-plane"></i>';
            this.messageInput.disabled = false;
        }
    }
    
    scrollToBottom() {
        this.chatMessages.scrollTop = this.chatMessages.scrollHeight;
    }
    
    async loadTasks() {
        try {
            const response = await fetch('/api/tasks');
            const data = await response.json();
            
            if (data.tasks) {
                this.updateTaskList(data.tasks);
            }
        } catch (error) {
            console.error('Error loading tasks:', error);
        }
    }
    
    updateTaskList(tasks) {
        if (!tasks || tasks.length === 0) {
            this.showEmptyTaskState();
            return;
        }
        
        // Sort tasks by start time
        tasks.sort((a, b) => a.start_time - b.start_time);
        
        const tasksHtml = tasks.map(task => {
            const startTime = this.formatMilitaryTime(task.start_time);
            const endTime = this.formatMilitaryTime(task.end_time);
            const duration = this.calculateDuration(task.start_time, task.end_time);
            const taskId = `task-${task.start_time}-${task.end_time}`;
            const isCompleted = task.completed || false;
            
            const completionIndicator = isCompleted ? 
                `<div class="task-completion-indicator"><i class="fas fa-check-circle"></i></div>` : '';
            
            const completedClass = isCompleted ? 'task-completed' : '';
            
            return `
                <div class="task-item ${completedClass}" id="${taskId}" data-task-name="${task.name}" data-start-time="${task.start_time}" data-end-time="${task.end_time}" data-completed="${isCompleted}">
                    <div class="task-header">
                        ${completionIndicator}
                        <div class="task-name">${task.name}</div>
                        <div class="task-time">${startTime} - ${endTime}</div>
                    </div>
                    <div class="task-duration">
                        <i class="fas fa-clock me-1"></i>
                        Duration: ${duration}
                    </div>
                </div>
            `;
        }).join('');
        
        this.taskList.innerHTML = tasksHtml;
    }
    
    animateCompletedTasks(completedTasks) {
        completedTasks.forEach(task => {
            const taskId = `task-${task.start_time}-${task.end_time}`;
            const taskElement = document.getElementById(taskId);
            
            if (taskElement) {
                // Mark task as completed permanently
                taskElement.classList.add('task-completed');
                taskElement.dataset.completed = 'true';
                
                // Add permanent completion indicator
                const completionIndicator = document.createElement('div');
                completionIndicator.className = 'task-completion-indicator';
                completionIndicator.innerHTML = `
                    <i class="fas fa-check-circle"></i>
                `;
                
                // Insert at the beginning of task header
                const taskHeader = taskElement.querySelector('.task-header');
                taskHeader.insertBefore(completionIndicator, taskHeader.firstChild);
                
                // Brief success animation
                taskElement.classList.add('task-completing');
                setTimeout(() => {
                    taskElement.classList.remove('task-completing');
                }, 1000);
            }
        });
    }
    
    showEmptyTaskState() {
        this.taskList.innerHTML = `
            <div class="empty-state">
                <i class="fas fa-calendar-check"></i>
                <p>No tasks scheduled yet</p>
                <small>Start a conversation to add your first task!</small>
            </div>
        `;
    }
    
    formatMilitaryTime(militaryTime) {
        const timeStr = militaryTime.toString().padStart(4, '0');
        const hours = parseInt(timeStr.substr(0, 2));
        const minutes = timeStr.substr(2, 2);
        
        if (hours === 0) {
            return `12:${minutes} AM`;
        } else if (hours < 12) {
            return `${hours}:${minutes} AM`;
        } else if (hours === 12) {
            return `12:${minutes} PM`;
        } else {
            return `${hours - 12}:${minutes} PM`;
        }
    }
    
    calculateDuration(startTime, endTime) {
        const start = parseInt(startTime.toString().padStart(4, '0'));
        const end = parseInt(endTime.toString().padStart(4, '0'));
        
        const startHours = Math.floor(start / 100);
        const startMinutes = start % 100;
        const endHours = Math.floor(end / 100);
        const endMinutes = end % 100;
        
        const startTotalMinutes = startHours * 60 + startMinutes;
        const endTotalMinutes = endHours * 60 + endMinutes;
        
        const durationMinutes = endTotalMinutes - startTotalMinutes;
        
        if (durationMinutes < 60) {
            return `${durationMinutes}m`;
        } else {
            const hours = Math.floor(durationMinutes / 60);
            const minutes = durationMinutes % 60;
            return minutes > 0 ? `${hours}h ${minutes}m` : `${hours}h`;
        }
    }
}

// Initialize the app when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    new LifeCoachApp();
});

// Handle keyboard shortcuts
document.addEventListener('keydown', (e) => {
    // Ctrl/Cmd + Enter to send message
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
        document.getElementById('chatForm').dispatchEvent(new Event('submit'));
    }
});
