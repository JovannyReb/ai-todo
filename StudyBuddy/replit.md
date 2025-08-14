# Overview

This is an AI Life Coach application built with Flask and LangGraph that helps users manage their daily tasks and provides coaching through conversational interactions. The system uses Anthropic's Claude AI to provide intelligent responses and task management capabilities through a web-based chat interface.

## Recent Updates (August 2025)
- **Task Completion Animations**: Tasks now display beautiful completion animations with green pulse effects and checkmark overlays when marked complete
- **Session Persistence**: Fixed Flask session management to ensure task state persists correctly across requests
- **Single Task Removal**: Resolved bugs where completing one task would remove all tasks - now only the specific completed task is removed
- **Visual Feedback System**: Added smooth slide-away animations after task completion with 2-second display time

# User Preferences

Preferred communication style: Simple, everyday language.

# System Architecture

## Frontend Architecture
- **Single Page Application**: HTML template with vanilla JavaScript for chat interface
- **Bootstrap Framework**: Responsive UI with pre-built components
- **Real-time Chat Interface**: Asynchronous message handling with loading states
- **Task Management Dashboard**: Side panel displaying current tasks with completion tracking

## Backend Architecture
- **Flask Web Framework**: RESTful API endpoints for chat and task management
- **LangGraph State Management**: Conversational AI flow using state graphs for complex interactions
- **SQLAlchemy ORM**: Database abstraction layer with declarative models
- **Session-based Architecture**: Stateful conversations with persistent storage

## Database Design
- **User Sessions Table**: Stores conversation history and session metadata
- **Tasks Table**: Manages task details with time slots and completion status
- **SQLite/PostgreSQL Support**: Flexible database backend with environment-based configuration

## AI Integration
- **Anthropic Claude Model**: Uses claude-sonnet-4-20250514 for natural language processing
- **LangChain Integration**: Tool-based architecture for task manipulation
- **Custom State Reduction**: Specialized logic for task list management
- **Tool System**: Structured functions for adding/removing/completing tasks

## Key Design Patterns
- **State Graph Pattern**: LangGraph manages conversation flow and state transitions
- **Tool-based Architecture**: Modular functions for specific task operations
- **Session Management**: Persistent user sessions with conversation history
- **Custom Reducers**: Specialized state management for task operations

# External Dependencies

## AI Services
- **Anthropic API**: Claude AI model for conversational intelligence
- **LangChain/LangGraph**: Framework for building AI applications with state management

## Database
- **PostgreSQL**: Primary database for production (with SQLite fallback)
- **SQLAlchemy**: ORM for database operations

## Frontend Libraries
- **Bootstrap 5.3.0**: UI framework and responsive design
- **Font Awesome 6.4.0**: Icon library for interface elements

## Python Libraries
- **Flask**: Web application framework
- **Flask-SQLAlchemy**: Database integration
- **Pydantic**: Data validation and serialization
- **LangChain Anthropic**: AI model integration

## Environment Configuration
- **DATABASE_URL**: Database connection string
- **ANTHROPIC_API_KEY**: Authentication for Claude AI
- **FLASK_SECRET_KEY**: Session security key