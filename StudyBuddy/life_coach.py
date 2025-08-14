import os
import json
from typing import Annotated, List, Dict, Any
from datetime import datetime
from langchain_core.tools import tool, InjectedToolCallId
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langgraph.graph import START, StateGraph
from langgraph.types import Command
from langgraph.prebuilt import tools_condition, ToolNode
from pydantic import BaseModel
from langgraph.graph import MessagesState
from langchain_anthropic import ChatAnthropic
from models import db, UserSession

# The newest Anthropic model is "claude-sonnet-4-20250514", not "claude-3-7-sonnet-20250219", "claude-3-5-sonnet-20241022" nor "claude-3-sonnet-20240229"
llm = ChatAnthropic(
    model="claude-sonnet-4-20250514",
    api_key=os.getenv("ANTHROPIC_API_KEY")
)

class Task(BaseModel):
    name: str
    timeslot: tuple[int, int]
    add_or_remove_flag: bool

def custom_reduce(left: List[Task], right: List[Task]) -> List[Task]:
    result = left.copy()  # Make a copy to avoid modifying the original
    for task in right:
        if task.add_or_remove_flag:
            result.append(task)
        else:
            result = [t for t in result if not (t.name == task.name and t.timeslot == task.timeslot)]
    return result

class LifeCoachState(MessagesState):
    tasks: Annotated[List[Task], custom_reduce]
    completed_tasks: Annotated[List[Task], lambda left, right: right if right else left] = []

class LifeCoachSystem:
    """Main system for handling life coach interactions"""
    
    def __init__(self):
        self.sessions: Dict[str, Dict] = {}  # In-memory session storage
        self.graph = self._build_graph()
    
    def _build_graph(self):
        """Build the LangGraph conversation flow"""
        
        # --- TOOLS ---
        @tool
        def remove_completed_task(
            task: str,
            start_time: int,
            end_time: int,
            tool_call_id: Annotated[str, InjectedToolCallId] = ""
        ) -> Command:
            """Removes completed tasks from the task list."""
            removed_task = Task(name=task, add_or_remove_flag=False, timeslot=(start_time, end_time))
            completed_task = Task(name=task, add_or_remove_flag=True, timeslot=(start_time, end_time))
            return Command(update={
                "tasks": [removed_task],
                "completed_tasks": [completed_task],
                "messages": [
                    ToolMessage(
                        f"✅ Completed '{task}' - Great job!",
                        tool_call_id=tool_call_id
                    )
                ]
            })

        @tool
        def create_new_task(
            task: str,
            start_time: int,
            end_time: int,
            tool_call_id: Annotated[str, InjectedToolCallId] = ""
        ) -> Command:
            """Add a new task to the task list."""
            new_task = Task(name=task, add_or_remove_flag=True, timeslot=(start_time, end_time))
            return Command(update={
                "tasks": [new_task], 
                "messages": [
                    ToolMessage(
                        f"Task '{task}' added successfully.",
                        tool_call_id=tool_call_id
                    )
                ]
            })
        
        # Tools list
        TOOLS = [remove_completed_task, create_new_task]
        llm_with_tools = llm.bind_tools(TOOLS)
        
        # System prompt
        system_prompt = """ You are a friendly AI Life Coach who conducts daily check-ins with the user. Today is {date} ({weekday}).

Your job is to help them reflect on their day, update their task list, and organize their schedule intelligently. You have two main functions: adding new tasks and removing completed tasks.

**IMPORTANT: Always use military time format (0000 to 2359) for all time specifications.**

Follow this process step by step:

1. **Review Today:**
   - Greet the user warmly and ask what tasks they completed today.
   - For each task the user says they finished, use the remove_completed_task tool to remove it from the list.
   - If the user starts by mentioning tasks they need to do (instead of completed tasks), that's not a problem: skip the completed-tasks step and go straight to adding the mentioned tasks to the task list.

2. **Add New Tasks & Organize Schedule:**
   - Ask if there are any new tasks or responsibilities to add to the list.
   - If the user mentions a new task, you MUST add every single one using the create_new_task tool.
   - **Time Slot Management:**
     - If the user specifies a time slot (e.g., "at 3pm", "from 2-4pm"), NEVER change it. Work around their schedule.
     - If the user only specifies a starting time (e.g., "at 3pm"), estimate the task duration yourself based on the task type and add an appropriate end time.
     - If the user doesn't specify any time, YOU must decide when it should be scheduled based on urgency, task type, and available time slots.
     - NEVER schedule two tasks in the same time slot. If there's a conflict, find the next available time slot.
     - Consider task priority, duration, and dependencies when scheduling.
     - **Always convert times to military format (e.g., 3pm = 1500, 2am = 0200, 11:30am = 1130).**

3. **Schedule Organization Rules:**
   - Always check for time conflicts before adding new tasks.
   - For tasks without specified times, prioritize urgent tasks and schedule them earlier in the day.
   - Estimate task duration based on task type (e.g., "Call mom" = 30 minutes, "Write report" = 2 hours, "Exercise" = 1 hour).
   - If a user-specified time conflicts with existing tasks, find the next available slot and inform the user.
   - Be proactive about scheduling tasks that are due soon or are important.

**Important Rules:**
- Always use the appropriate tool for each step. Do not just acknowledge; actually update the state.
- If the user mentions a new task with a time, always include the time in the task name.
- Be friendly, supportive, and conversational throughout.
- Never mention the tools or your internal process to the user.
- After organizing the schedule, encourage the user and wish them a good day or restful night.
- Always maintain a conflict-free schedule by checking existing time slots before adding new tasks.
- **Use military time format (0000-2359) for all time inputs to the tools.**
- **If you need to modify a task (change time, name, etc.), first remove it using remove_completed_task, then add the modified version using create_new_task.**

CURRENT STATE:
- Tasks: {tasks}
"""
        
        def assistant(state: LifeCoachState):
            messages = state["messages"]
            tasks = state.get("tasks", [])
            now = datetime.now()
            formatted_prompt = system_prompt.format(
                date=now.strftime("%d/%m/%Y"),
                weekday=now.strftime("%A"),
                tasks=", ".join([f"{task.name} ({task.timeslot[0]:04d}-{task.timeslot[1]:04d})" for task in tasks if task.add_or_remove_flag])
            )
            response = llm_with_tools.invoke([SystemMessage(content=formatted_prompt)] + messages)
            return {"messages": [response]}
        
        # Build graph
        builder = StateGraph(LifeCoachState)
        builder.add_node("assistant", assistant)
        builder.add_node("tools", ToolNode(TOOLS))
        builder.add_edge(START, "assistant")
        builder.add_conditional_edges(
            "assistant",
            tools_condition,
        )
        builder.add_edge("tools", "assistant")
        
        return builder.compile()
    
    def process_message(self, message: str, session_id: str) -> Dict[str, Any]:
        """Process a user message and return the response"""
        
        # Initialize session if it doesn't exist
        if session_id not in self.sessions:
            self.sessions[session_id] = {
                'messages': [],
                'tasks': [],
                'completed_tasks': []
            }
        
        # Load session data from database
        session_data = self._load_session(session_id)
        
        # Add user message
        user_message = HumanMessage(content=message)
        session_data['messages'].append(user_message)
        
        # Create initial state - properly structured for LifeCoachState
        initial_state = LifeCoachState(
            messages=session_data['messages'],
            tasks=session_data['tasks'],
            completed_tasks=[]
        )
        
        # Process through graph
        final_state = self.graph.invoke(initial_state)
        
        # Extract assistant response
        assistant_message = final_state['messages'][-1].content
        
        # Update session data
        session_data['messages'] = final_state['messages']
        session_data['tasks'] = final_state.get('tasks', [])
        
        # Add newly completed tasks to permanent completed list
        if 'completed_tasks' in final_state:
            for completed_task in final_state['completed_tasks']:
                if hasattr(completed_task, 'add_or_remove_flag') and completed_task.add_or_remove_flag:
                    # Check if already in completed list
                    task_exists = any(
                        existing_task.name == completed_task.name and 
                        existing_task.timeslot == completed_task.timeslot
                        for existing_task in session_data.get('completed_tasks', [])
                    )
                    if not task_exists:
                        session_data['completed_tasks'].append(completed_task)
        
        # Save to database
        self._save_session(session_id, session_data)
        
        # Convert active tasks to dictionary format
        active_tasks_dict = []
        for task in session_data['tasks']:
            if hasattr(task, 'add_or_remove_flag') and task.add_or_remove_flag:
                active_tasks_dict.append({
                    'name': task.name,
                    'start_time': task.timeslot[0],
                    'end_time': task.timeslot[1],
                    'completed': False
                })
        
        # Convert completed tasks to dictionary format
        completed_tasks_dict = []
        for task in session_data.get('completed_tasks', []):
            if hasattr(task, 'add_or_remove_flag') and task.add_or_remove_flag:
                completed_tasks_dict.append({
                    'name': task.name,
                    'start_time': task.timeslot[0],
                    'end_time': task.timeslot[1],
                    'completed': True
                })
        
        # Combine all tasks for display
        all_tasks = active_tasks_dict + completed_tasks_dict
        
        # Get just newly completed tasks for animation
        animation_tasks = []
        if 'completed_tasks' in final_state:
            for task in final_state['completed_tasks']:
                if hasattr(task, 'add_or_remove_flag') and task.add_or_remove_flag:
                    animation_tasks.append({
                        'name': task.name,
                        'start_time': task.timeslot[0],
                        'end_time': task.timeslot[1]
                    })
        
        return {
            'message': assistant_message,
            'tasks': all_tasks,
            'completed_tasks': animation_tasks
        }
    
    def get_tasks(self, session_id: str) -> List[Dict[str, Any]]:
        """Get current tasks for a session"""
        if session_id not in self.sessions:
            session_data = self._load_session(session_id)
        else:
            session_data = self.sessions[session_id]
        
        # Get active tasks
        active_tasks = []
        for task in session_data['tasks']:
            if hasattr(task, 'add_or_remove_flag') and task.add_or_remove_flag:
                active_tasks.append({
                    'name': task.name,
                    'start_time': task.timeslot[0],
                    'end_time': task.timeslot[1],
                    'completed': False
                })
        
        # Get completed tasks
        completed_tasks = []
        for task in session_data.get('completed_tasks', []):
            if hasattr(task, 'add_or_remove_flag') and task.add_or_remove_flag:
                completed_tasks.append({
                    'name': task.name,
                    'start_time': task.timeslot[0],
                    'end_time': task.timeslot[1],
                    'completed': True
                })
        
        # Return all tasks combined
        return active_tasks + completed_tasks
    
    def clear_session(self, session_id: str):
        """Clear a session's data"""
        if session_id in self.sessions:
            del self.sessions[session_id]
        
        # Clear from database
        user_session = UserSession.query.filter_by(session_id=session_id).first()
        if user_session:
            db.session.delete(user_session)
            db.session.commit()
    
    def _load_session(self, session_id: str) -> Dict[str, Any]:
        """Load session data from database"""
        session_data = {
            'messages': [],
            'tasks': [],
            'completed_tasks': []
        }
        
        try:
            user_session = UserSession.query.filter_by(session_id=session_id).first()
        except Exception as e:
            print(f"Database error loading session {session_id}: {e}")
            # Return empty session data if database fails
            return session_data
        
        if user_session:
            try:
                conversation_history = json.loads(user_session.conversation_history)
                # Convert stored messages back to LangChain message objects
                for msg_data in conversation_history:
                    if msg_data['type'] == 'human':
                        session_data['messages'].append(HumanMessage(content=msg_data['content']))
                    elif msg_data['type'] == 'assistant':
                        # Reconstruct assistant message - simplified approach
                        session_data['messages'].append(HumanMessage(content=f"Assistant: {msg_data['content']}"))
                    elif msg_data['type'] == 'tasks':
                        # Load tasks from the conversation history
                        for task_data in msg_data.get('tasks', []):
                            task = Task(
                                name=task_data['name'],
                                timeslot=(task_data['start_time'], task_data['end_time']),
                                add_or_remove_flag=task_data.get('active', True)
                            )
                            session_data['tasks'].append(task)
                    elif msg_data['type'] == 'completed_tasks':
                        # Load completed tasks from the conversation history
                        for task_data in msg_data.get('tasks', []):
                            task = Task(
                                name=task_data['name'],
                                timeslot=(task_data['start_time'], task_data['end_time']),
                                add_or_remove_flag=True
                            )
                            session_data['completed_tasks'].append(task)
            except (json.JSONDecodeError, KeyError) as e:
                print(f"DEBUG: Error loading session {session_id}: {e}")
                pass
        

        
        # Store in memory
        self.sessions[session_id] = session_data
        
        return session_data
    
    def _save_session(self, session_id: str, session_data: Dict[str, Any]):
        """Save session data to database"""
        try:
            user_session = UserSession.query.filter_by(session_id=session_id).first()
            
            if not user_session:
                user_session = UserSession()
                user_session.session_id = session_id
                db.session.add(user_session)
        except Exception as e:
            print(f"Database error saving session {session_id}: {e}")
            # Store in memory only if database fails
            self.sessions[session_id] = session_data
            return
        
        # Convert messages to serializable format
        conversation_history = []
        for msg in session_data['messages']:
            if isinstance(msg, HumanMessage):
                conversation_history.append({
                    'type': 'human',
                    'content': msg.content
                })
            else:
                # Assistant or tool messages
                conversation_history.append({
                    'type': 'assistant',
                    'content': str(msg.content)
                })
        
        # Save current task state
        if session_data.get('tasks'):
            tasks_data = []
            for task in session_data['tasks']:
                if hasattr(task, 'add_or_remove_flag'):
                    tasks_data.append({
                        'name': task.name,
                        'start_time': task.timeslot[0],
                        'end_time': task.timeslot[1],
                        'active': task.add_or_remove_flag
                    })
            conversation_history.append({
                'type': 'tasks',
                'tasks': tasks_data
            })
        
        # Save completed tasks state
        if session_data.get('completed_tasks'):
            completed_tasks_data = []
            for task in session_data['completed_tasks']:
                if hasattr(task, 'add_or_remove_flag'):
                    completed_tasks_data.append({
                        'name': task.name,
                        'start_time': task.timeslot[0],
                        'end_time': task.timeslot[1],
                        'active': task.add_or_remove_flag
                    })
            conversation_history.append({
                'type': 'completed_tasks',
                'tasks': completed_tasks_data
            })

        
        user_session.conversation_history = json.dumps(conversation_history)
        user_session.updated_at = datetime.utcnow()
        
        try:
            db.session.commit()
        except Exception as e:
            print(f"Database commit error for session {session_id}: {e}")
            db.session.rollback()
            # Store in memory as fallback
            self.sessions[session_id] = session_data
            return
        
        # Update memory
        self.sessions[session_id] = session_data
