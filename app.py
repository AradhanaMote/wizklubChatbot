# app.py - Main Flask application for WizKlub Chatbot

from flask import Flask, render_template, request, jsonify, session
import json
import uuid
from datetime import datetime
import re
import os

app = Flask(__name__)
app.secret_key = 'wizklub_chatbot_secret_key_2024'

# Conversation state management
class ConversationState:
    def __init__(self):
        self.reset()
    
    def reset(self):
        self.current_step = 'greeting'
        self.user_type = None
        self.user_data = {
            'name': None,
            'email': None,
            'phone': None,
            'qualification_score': 0,
            'lead_score': 0
        }
        self.conversation_history = []
    
    def add_message(self, role, content):
        self.conversation_history.append({
            'role': role,
            'content': content,
            'timestamp': datetime.now().isoformat()
        })

# Store sessions (in production, use Redis or database)
sessions = {}

# Qualification questions for parents
parent_questions = [
    {
        'id': 'child_age',
        'question': "What is your child's age?",
        'options': ['4-5 years', '6-8 years', '9-11 years', '12-14 years'],
        'score_map': {'4-5 years': 5, '6-8 years': 10, '9-11 years': 8, '12-14 years': 6}
    },
    {
        'id': 'program_interest',
        'question': "Which program are you most interested in?",
        'options': ['Coding for Kids', 'Math Skills', 'English Skills', 'STEM Foundation', 'Not Sure'],
        'score_map': {'Coding for Kids': 10, 'Math Skills': 8, 'English Skills': 7, 'STEM Foundation': 9, 'Not Sure': 3}
    },
    {
        'id': 'previous_experience',
        'question': "Has your child tried any coding/STEM programs before?",
        'options': ['Yes, regularly', 'Yes, occasionally', 'No, but interested', 'No, first time'],
        'score_map': {'Yes, regularly': 8, 'Yes, occasionally': 6, 'No, but interested': 10, 'No, first time': 5}
    },
    {
        'id': 'time_commitment',
        'question': "How many hours per week can your child dedicate?",
        'options': ['1-2 hours', '3-4 hours', '5+ hours', 'Not sure'],
        'score_map': {'1-2 hours': 5, '3-4 hours': 10, '5+ hours': 8, 'Not sure': 3}
    }
]

# Qualification questions for schools
school_questions = [
    {
        'id': 'school_type',
        'question': "What type of school do you represent?",
        'options': ['Private School', 'Public School', 'International School', 'After-school Program', 'Other'],
        'score_map': {'Private School': 8, 'Public School': 10, 'International School': 9, 'After-school Program': 7, 'Other': 5}
    },
    {
        'id': 'grade_levels',
        'question': "Which grade levels are you targeting?",
        'options': ['Elementary (1-5)', 'Middle (6-8)', 'High (9-12)', 'All grades'],
        'score_map': {'Elementary (1-5)': 8, 'Middle (6-8)': 10, 'High (9-12)': 7, 'All grades': 9}
    },
    {
        'id': 'student_count',
        'question': "Approximately how many students would be interested?",
        'options': ['Less than 50', '50-200', '200-500', '500+'],
        'score_map': {'Less than 50': 5, '50-200': 8, '200-500': 10, '500+': 9}
    },
    {
        'id': 'timeline',
        'question': "When are you looking to implement this program?",
        'options': ['Immediately', 'Next semester', 'Next academic year', 'Just exploring'],
        'score_map': {'Immediately': 10, 'Next semester': 8, 'Next academic year': 6, 'Just exploring': 4}
    }
]

@app.route('/')
def index():
    """Render the main chat interface"""
    return render_template('chat.html')

@app.route('/api/chat/start', methods=['POST'])
def start_chat():
    """Initialize a new chat session"""
    session_id = str(uuid.uuid4())
    sessions[session_id] = ConversationState()
    
    welcome_message = {
        'type': 'greeting',
        'content': "👋 Hi! Welcome to WizKlub! I'm here to help you explore our STEM programs. Are you a:",
        'options': ['Parent 👨‍👩‍👧‍👦', 'School Representative 🏫'],
        'session_id': session_id
    }
    
    return jsonify(welcome_message)

@app.route('/api/chat/message', methods=['POST'])
def handle_message():
    """Process user messages"""
    data = request.json
    session_id = data.get('session_id')
    message = data.get('message', '').strip()
    
    if session_id not in sessions:
        return jsonify({'error': 'Session expired'}), 400
    
    state = sessions[session_id]
    state.add_message('user', message)
    
    response = process_conversation(state, message)
    state.add_message('bot', response['content'])
    
    return jsonify(response)

def process_conversation(state, message):
    """Main conversation logic"""
    
    # Step 1: Greeting and user type selection
    if state.current_step == 'greeting':
        if 'parent' in message.lower():
            state.user_type = 'parent'
            state.current_step = 'collect_name'
            return {
                'type': 'input',
                'content': "Great! I'd love to help you find the perfect program for your child. What's your name?",
                'field': 'name'
            }
        elif 'school' in message.lower():
            state.user_type = 'school'
            state.current_step = 'collect_name'
            return {
                'type': 'input',
                'content': "Excellent! I'll help you explore partnership opportunities for your school. What's your name?",
                'field': 'name'
            }
        else:
            return {
                'type': 'options',
                'content': "I didn't quite catch that. Are you a:",
                'options': ['Parent', 'School Representative']
            }
    
    # Step 2: Collect name
    elif state.current_step == 'collect_name':
        if validate_name(message):
            state.user_data['name'] = message
            state.current_step = 'collect_email'
            return {
                'type': 'input',
                'content': f"Nice to meet you, {message}! What's your email address?",
                'field': 'email'
            }
        else:
            return {
                'type': 'input',
                'content': "Please enter a valid name (at least 2 characters):",
                'field': 'name'
            }
    
    # Step 3: Collect email
    elif state.current_step == 'collect_email':
        if validate_email(message):
            state.user_data['email'] = message
            state.current_step = 'collect_phone'
            return {
                'type': 'input',
                'content': "Great! And your phone number?",
                'field': 'phone'
            }
        else:
            return {
                'type': 'input',
                'content': "Please enter a valid email address:",
                'field': 'email'
            }
    
    # Step 4: Collect phone
    elif state.current_step == 'collect_phone':
        if validate_phone(message):
            state.user_data['phone'] = message
            state.current_step = 'qualification'
            state.current_question_index = 0
            
            # Start qualification based on user type
            if state.user_type == 'parent':
                question = parent_questions[0]
                return {
                    'type': 'options',
                    'content': question['question'],
                    'options': question['options']
                }
            else:
                question = school_questions[0]
                return {
                    'type': 'options',
                    'content': question['question'],
                    'options': question['options']
                }
        else:
            return {
                'type': 'input',
                'content': "Please enter a valid 10-digit phone number:",
                'field': 'phone'
            }
    
    # Step 5: Qualification questions
    elif state.current_step == 'qualification':
        questions = parent_questions if state.user_type == 'parent' else school_questions
        current_idx = state.current_question_index
        
        # Process answer
        if current_idx > 0:  # Skip for first question (already asked)
            prev_question = questions[current_idx - 1]
            score = prev_question['score_map'].get(message, 0)
            state.user_data['qualification_score'] += score
        
        # Check if more questions
        if current_idx < len(questions):
            question = questions[current_idx]
            state.current_question_index += 1
            return {
                'type': 'options',
                'content': question['question'],
                'options': question['options']
            }
        else:
            # Qualification complete - calculate lead score
            state.current_step = 'complete'
            lead_score = calculate_lead_score(state)
            state.user_data['lead_score'] = lead_score
            
            # Generate response based on score
            return generate_completion_response(state, lead_score)
    
    # Default response
    return {
        'type': 'text',
        'content': "I'm here to help! Would you like to book a demo or speak with our team?"
    }

def validate_name(name):
    """Validate name input"""
    return len(name.strip()) >= 2 and all(c.isalpha() or c.isspace() for c in name)

def validate_email(email):
    """Validate email format"""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None

def validate_phone(phone):
    """Validate phone number (simple check for 10 digits)"""
    digits = re.sub(r'\D', '', phone)
    return len(digits) >= 10

def calculate_lead_score(state):
    """Calculate lead score based on qualification answers"""
    base_score = state.user_data['qualification_score']
    
    # Add points for complete information
    if all(state.user_data.values()):
        base_score += 10
    
    # Normalize to 0-100
    max_possible = 50  # Maximum from qualification (4 questions * max 10-13)
    normalized_score = min(100, int((base_score / max_possible) * 100))
    
    return normalized_score

def generate_completion_response(state, lead_score):
    """Generate completion message based on lead score"""
    
    if lead_score >= 70:
        # Hot lead
        response = {
            'type': 'booking',
            'content': f"🎯 Based on your responses, you're an excellent fit for WizKlub! "
                      f"Your lead score is {lead_score}/100.\n\n"
                      f"Would you like to schedule a demo call with our team? "
                      f"We can show you exactly how our programs work and answer all your questions.",
            'booking_link': '/book-demo',
            'show_cta': True
        }
    elif lead_score >= 40:
        # Warm lead
        response = {
            'type': 'info',
            'content': f"📚 Thank you for your interest in WizKlub! Your lead score is {lead_score}/100.\n\n"
                      f"I think you'd benefit from speaking with one of our program advisors. "
                      f"They can help you understand which program would work best for you.\n\n"
                      f"Would you like to book a free consultation call?",
            'booking_link': '/book-consultation',
            'show_cta': True
        }
    else:
        # Cold lead - provide information first
        response = {
            'type': 'info',
            'content': f"💡 Thank you for sharing your information! Your lead score is {lead_score}/100.\n\n"
                      f"Based on your responses, I'd like to share some information about our programs:\n\n"
                      f"• Coding for Kids (ages 6-14)\n"
                      f"• Math Skills Development\n"
                      f"• English Communication\n"
                      f"• STEM Foundation Programs\n\n"
                      f"Would you like to receive a brochure or book a demo to learn more?",
            'options': ['Send Brochure', 'Book Demo', 'Talk to Advisor'],
            'show_cta': True
        }
    
    # Add summary
    response['summary'] = {
        'name': state.user_data['name'],
        'email': state.user_data['email'],
        'phone': state.user_data['phone'],
        'type': state.user_type,
        'lead_score': lead_score
    }
    
    return response

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=app.config['DEBUG'])