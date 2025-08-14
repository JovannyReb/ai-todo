import os
import json
from datetime import datetime
from flask import Flask, render_template, request, jsonify, session
from models import db

# Create the app
app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "life-coach-secret-key-2024")

# Configure the database
database_url = os.environ.get("DATABASE_URL")
if database_url and database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql://", 1)

app.config["SQLALCHEMY_DATABASE_URI"] = database_url or "sqlite:///life_coach.db"
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
    "pool_recycle": 300,
    "pool_pre_ping": True,
}

# Initialize the app with the extension
db.init_app(app)

# Global variable for life coach system
life_coach = None

def get_life_coach():
    """Get or initialize the life coach system"""
    global life_coach
    if life_coach is None:
        from life_coach import LifeCoachSystem
        life_coach = LifeCoachSystem()
    return life_coach

@app.route('/')
def index():
    """Main chat interface"""
    return render_template('index.html')

@app.route('/api/chat', methods=['POST'])
def chat():
    """Handle chat messages from the frontend"""
    try:
        data = request.get_json()
        user_message = data.get('message', '').strip()
        
        if not user_message:
            return jsonify({
                'error': 'Message cannot be empty'
            }), 400
        
        # Get or create session ID
        session_id = session.get('session_id')
        if not session_id:
            session_id = f"session_{datetime.now().timestamp()}"
            session['session_id'] = session_id
        
        # Process message through life coach system
        coach = get_life_coach()
        response = coach.process_message(user_message, session_id)
        
        return jsonify({
            'response': response['message'],
            'tasks': response['tasks'],
            'completed_tasks': response.get('completed_tasks', []),
            'session_id': session_id
        })
        
    except Exception as e:
        app.logger.error(f"Error processing chat message: {str(e)}")
        return jsonify({
            'error': 'Sorry, I encountered an error. Please try again.'
        }), 500

@app.route('/api/tasks', methods=['GET'])
def get_tasks():
    """Get current tasks for the session"""
    try:
        session_id = session.get('session_id')
        if not session_id:
            return jsonify({'tasks': []})
        
        coach = get_life_coach()
        tasks = coach.get_tasks(session_id)
        return jsonify({'tasks': tasks})
        
    except Exception as e:
        app.logger.error(f"Error getting tasks: {str(e)}")
        return jsonify({
            'error': 'Could not retrieve tasks'
        }), 500

@app.route('/api/clear', methods=['POST'])
def clear_session():
    """Clear current session and start fresh"""
    try:
        session_id = session.get('session_id')
        if session_id:
            coach = get_life_coach()
            coach.clear_session(session_id)
            session.pop('session_id', None)
        
        return jsonify({'status': 'Session cleared'})
        
    except Exception as e:
        app.logger.error(f"Error clearing session: {str(e)}")
        return jsonify({
            'error': 'Could not clear session'
        }), 500

@app.route('/health')
def health():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.now().isoformat()
    })

with app.app_context():
    # Make sure to import the models here or their tables won't be created
    import models  # noqa: F401
    db.create_all()

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
