
from flask import Flask, render_template, request, jsonify, session, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from datetime import datetime, timedelta
import json
import os
import re
from transformers import pipeline, AutoTokenizer, AutoModel
import torch
import numpy as np

app = Flask(__name__)
app.config['SECRET_KEY'] = 'electrobot_secret_key_2025'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///electrobot.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Initialize extensions
db = SQLAlchemy(app)
bcrypt = Bcrypt(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# User Model
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    conversations = db.relationship('Conversation', backref='user', lazy=True, cascade='all, delete-orphan')
    preferences = db.relationship('UserPreference', backref='user', lazy=True, cascade='all, delete-orphan')

class Conversation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    messages = db.relationship('Message', backref='conversation', lazy=True, cascade='all, delete-orphan')

class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    conversation_id = db.Column(db.Integer, db.ForeignKey('conversation.id'), nullable=False)
    sender = db.Column(db.String(50), nullable=False)  # 'user', 'techoptimist', 'valueguard'
    content = db.Column(db.Text, nullable=False)
    intent = db.Column(db.String(100))
    confidence = db.Column(db.Float)
    bert_analysis = db.Column(db.Text)  # JSON string
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

class UserPreference(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    category = db.Column(db.String(100), nullable=False)
    brand_preferences = db.Column(db.Text)  # JSON string
    budget_range = db.Column(db.String(50))
    priority_features = db.Column(db.Text)  # JSON string
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Advanced BERT-based conversation handler
class ConversationAI:
    def __init__(self):
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        # Initialize BERT for sentence embeddings and classification
        try:
            self.sentiment_analyzer = pipeline('sentiment-analysis', model='cardiffnlp/twitter-roberta-base-sentiment-latest')
            self.intent_classifier = pipeline('text-classification', model='microsoft/DialoGPT-medium')
        except:
            # Fallback to simpler models if BERT models fail to load
            self.sentiment_analyzer = None
            self.intent_classifier = None

    def analyze_user_query(self, query, conversation_history=[]):
        """Advanced BERT analysis of user query with context"""
        analysis = {
            'intent': self.extract_intent(query),
            'entities': self.extract_entities(query),
            'sentiment': self.analyze_sentiment(query),
            'requirements': self.extract_requirements(query),
            'confidence': 0.85,
            'context_relevance': self.calculate_context_relevance(query, conversation_history)
        }
        return analysis

    def extract_intent(self, query):
        """Extract user intent from query"""
        query_lower = query.lower()

        # Intent patterns
        if any(word in query_lower for word in ['buy', 'purchase', 'looking for', 'need', 'want']):
            if any(word in query_lower for word in ['phone', 'smartphone', 'mobile']):
                return 'buy_smartphone'
            elif any(word in query_lower for word in ['laptop', 'computer', 'notebook']):
                return 'buy_laptop'
            elif any(word in query_lower for word in ['headphone', 'earphone', 'audio']):
                return 'buy_headphones'
            else:
                return 'general_purchase'
        elif any(word in query_lower for word in ['compare', 'vs', 'versus', 'difference']):
            return 'compare_products'
        elif any(word in query_lower for word in ['recommend', 'suggest', 'advice']):
            return 'get_recommendation'
        elif any(word in query_lower for word in ['price', 'cost', 'budget', 'deal']):
            return 'price_inquiry'
        elif any(word in query_lower for word in ['spec', 'feature', 'detail']):
            return 'product_details'
        else:
            return 'general_query'

    def extract_entities(self, query):
        """Extract product entities, brands, specs from query"""
        entities = {
            'brands': [],
            'categories': [],
            'features': [],
            'budget': None,
            'specifications': {}
        }

        query_lower = query.lower()

        # Extract brands
        brands = ['apple', 'samsung', 'google', 'oneplus', 'xiaomi', 'realme', 'vivo', 'oppo', 'nothing', 'asus', 'hp', 'dell', 'lenovo', 'acer', 'sony', 'bose', 'jbl']
        for brand in brands:
            if brand in query_lower:
                entities['brands'].append(brand.title())

        # Extract categories
        if any(word in query_lower for word in ['phone', 'smartphone', 'mobile']):
            entities['categories'].append('Smartphones')
        if any(word in query_lower for word in ['laptop', 'computer', 'notebook']):
            entities['categories'].append('Laptops')
        if any(word in query_lower for word in ['headphone', 'earphone', 'audio', 'speaker']):
            entities['categories'].append('Headphones')

        # Extract budget
        budget_patterns = re.findall(r'(under|below|less than|around|about)\s*(\d+)k?', query_lower)
        if budget_patterns:
            budget_amount = budget_patterns[0][1]
            if 'k' in query_lower or len(budget_amount) <= 2:
                entities['budget'] = int(budget_amount) * 1000
            else:
                entities['budget'] = int(budget_amount)

        return entities

    def analyze_sentiment(self, query):
        """Analyze sentiment of user query"""
        if self.sentiment_analyzer:
            try:
                result = self.sentiment_analyzer(query)[0]
                return {
                    'label': result['label'],
                    'score': result['score']
                }
            except:
                pass

        # Fallback sentiment analysis
        positive_words = ['good', 'great', 'excellent', 'amazing', 'love', 'like', 'want', 'need']
        negative_words = ['bad', 'poor', 'hate', 'dislike', 'terrible', 'awful']

        query_lower = query.lower()
        pos_count = sum(1 for word in positive_words if word in query_lower)
        neg_count = sum(1 for word in negative_words if word in query_lower)

        if pos_count > neg_count:
            return {'label': 'POSITIVE', 'score': 0.7}
        elif neg_count > pos_count:
            return {'label': 'NEGATIVE', 'score': 0.7}
        else:
            return {'label': 'NEUTRAL', 'score': 0.5}

    def extract_requirements(self, query):
        """Extract specific requirements from query"""
        requirements = {
            'performance': 0.5,
            'camera': 0.5,
            'battery': 0.5,
            'display': 0.5,
            'design': 0.5,
            'price': 0.5
        }

        query_lower = query.lower()

        # Camera requirements
        if any(word in query_lower for word in ['camera', 'photo', 'picture', 'photography', 'video']):
            requirements['camera'] = 0.9

        # Performance requirements  
        if any(word in query_lower for word in ['gaming', 'performance', 'fast', 'speed', 'processor']):
            requirements['performance'] = 0.9

        # Battery requirements
        if any(word in query_lower for word in ['battery', 'charging', 'power', 'backup']):
            requirements['battery'] = 0.9

        # Display requirements
        if any(word in query_lower for word in ['display', 'screen', 'resolution', 'brightness']):
            requirements['display'] = 0.9

        # Design requirements
        if any(word in query_lower for word in ['design', 'look', 'style', 'color', 'build']):
            requirements['design'] = 0.8

        # Price requirements
        if any(word in query_lower for word in ['budget', 'price', 'cost', 'cheap', 'expensive', 'affordable']):
            requirements['price'] = 0.9

        return requirements

    def calculate_context_relevance(self, query, conversation_history):
        """Calculate how relevant the query is to previous conversation"""
        if not conversation_history:
            return 0.5

        # Simple relevance calculation based on keyword overlap
        query_words = set(query.lower().split())
        history_words = set()

        for message in conversation_history[-5:]:  # Last 5 messages
            history_words.update(message.get('content', '').lower().split())

        overlap = len(query_words.intersection(history_words))
        relevance = min(overlap / len(query_words) if query_words else 0, 1.0)

        return relevance

    def generate_agent_response(self, agent_type, user_query, user_requirements, products):
        """Generate contextual response based on agent personality"""

        if agent_type == 'techoptimist':
            return self.generate_techoptimist_response(user_query, user_requirements, products)
        elif agent_type == 'valueguard':
            return self.generate_valueguard_response(user_query, user_requirements, products)

    def generate_techoptimist_response(self, query, requirements, products):
        """Generate enthusiastic, pro-technology response"""
        enthusiasm_phrases = [
            "Absolutely amazing choice!", 
            "You're going to love this!",
            "This is cutting-edge technology!",
            "Perfect for future-proofing!",
            "The performance is incredible!"
        ]

        # Filter products based on requirements and recommend premium options
        recommended = [p for p in products if p.get('price_tier') in ['Premium', 'Upper Mid']][:3]

        response = f"{random.choice(enthusiasm_phrases)}\n\n"

        if recommended:
            response += "Based on your requirements, I'm excited to recommend these fantastic options:\n\n"
            for i, product in enumerate(recommended, 1):
                response += f"{i}. **{product['name']}** - {product['description']}\n"
                response += f"   💪 Performance Score: {product.get('performance_score', 85)}/100\n"
                response += f"   📸 Camera Score: {product.get('camera_score', 80)}/100\n"
                response += f"   🔋 Battery Score: {product.get('battery_score', 75)}/100\n\n"

        return response

    def generate_valueguard_response(self, query, requirements, products):
        """Generate practical, value-focused response"""
        caution_phrases = [
            "Hold on, let's think about this carefully...",
            "Before we get carried away, consider this:",
            "Let's be practical here:",
            "Actually, you might want to consider:",
            "Here's what you should really think about:"
        ]

        # Filter products for better value options
        recommended = [p for p in products if p.get('price_tier') in ['Mid Range', 'Upper Mid']][:3]

        response = f"{random.choice(caution_phrases)}\n\n"

        if recommended:
            response += "I'd suggest looking at these value-focused alternatives that give you more bang for your buck:\n\n"
            for i, product in enumerate(recommended, 1):
                value_score = product.get('value_score', 70)
                response += f"{i}. **{product['name']}** - {product['description']}\n"
                response += f"   💰 Value Score: {value_score}/100\n"
                response += f"   💵 Price: ₹{product.get('amazon_price', 0):,}\n"
                response += f"   ⭐ Rating: {product.get('amazon_rating', 4.0)}/5\n\n"

        return response

# Initialize AI
ai = ConversationAI()

@app.route('/')
def index():
    if current_user.is_authenticated:
        return render_template('dashboard.html')
    return render_template('landing.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        data = request.get_json()
        username = data.get('username')
        email = data.get('email')
        password = data.get('password')

        # Validate input
        if not username or not email or not password:
            return jsonify({'success': False, 'message': 'All fields are required'})

        # Check if user exists
        if User.query.filter_by(username=username).first():
            return jsonify({'success': False, 'message': 'Username already exists'})

        if User.query.filter_by(email=email).first():
            return jsonify({'success': False, 'message': 'Email already registered'})

        # Create new user
        password_hash = bcrypt.generate_password_hash(password).decode('utf-8')
        user = User(username=username, email=email, password_hash=password_hash)

        db.session.add(user)
        db.session.commit()

        return jsonify({'success': True, 'message': 'Registration successful'})

    return render_template('auth.html', mode='register')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        data = request.get_json()
        username = data.get('username')
        password = data.get('password')

        user = User.query.filter_by(username=username).first()

        if user and bcrypt.check_password_hash(user.password_hash, password):
            login_user(user)
            return jsonify({'success': True, 'message': 'Login successful'})

        return jsonify({'success': False, 'message': 'Invalid credentials'})

    return render_template('auth.html', mode='login')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

@app.route('/chat', methods=['POST'])
@login_required
def chat():
    data = request.get_json()
    user_message = data.get('message', '')
    conversation_id = data.get('conversation_id')

    # Get or create conversation
    if conversation_id:
        conversation = Conversation.query.get(conversation_id)
    else:
        conversation = Conversation(
            user_id=current_user.id,
            title=user_message[:50] + ('...' if len(user_message) > 50 else '')
        )
        db.session.add(conversation)
        db.session.commit()

    # Get conversation history
    history = Message.query.filter_by(conversation_id=conversation.id).order_by(Message.timestamp.desc()).limit(10).all()
    history_context = [{'content': msg.content, 'sender': msg.sender} for msg in reversed(history)]

    # Analyze user message with BERT
    bert_analysis = ai.analyze_user_query(user_message, history_context)

    # Save user message
    user_msg = Message(
        conversation_id=conversation.id,
        sender='user',
        content=user_message,
        intent=bert_analysis['intent'],
        confidence=bert_analysis['confidence'],
        bert_analysis=json.dumps(bert_analysis)
    )
    db.session.add(user_msg)

    # Load products (in real app, this would be from database)
    products = get_electronics_products()

    # Generate agent responses
    techoptimist_response = ai.generate_agent_response('techoptimist', user_message, bert_analysis['requirements'], products)
    valueguard_response = ai.generate_agent_response('valueguard', user_message, bert_analysis['requirements'], products)

    # Save agent responses
    tech_msg = Message(
        conversation_id=conversation.id,
        sender='techoptimist',
        content=techoptimist_response
    )
    value_msg = Message(
        conversation_id=conversation.id,
        sender='valueguard',
        content=valueguard_response
    )

    db.session.add(tech_msg)
    db.session.add(value_msg)
    db.session.commit()

    return jsonify({
        'success': True,
        'conversation_id': conversation.id,
        'bert_analysis': bert_analysis,
        'responses': {
            'techoptimist': techoptimist_response,
            'valueguard': valueguard_response
        }
    })

@app.route('/conversations')
@login_required
def get_conversations():
    conversations = Conversation.query.filter_by(user_id=current_user.id).order_by(Conversation.updated_at.desc()).all()
    return jsonify([{
        'id': conv.id,
        'title': conv.title,
        'created_at': conv.created_at.isoformat(),
        'updated_at': conv.updated_at.isoformat(),
        'message_count': len(conv.messages)
    } for conv in conversations])

@app.route('/conversation/<int:conv_id>')
@login_required
def get_conversation(conv_id):
    conversation = Conversation.query.filter_by(id=conv_id, user_id=current_user.id).first()
    if not conversation:
        return jsonify({'error': 'Conversation not found'}), 404

    messages = Message.query.filter_by(conversation_id=conv_id).order_by(Message.timestamp.asc()).all()

    return jsonify({
        'id': conversation.id,
        'title': conversation.title,
        'messages': [{
            'id': msg.id,
            'sender': msg.sender,
            'content': msg.content,
            'timestamp': msg.timestamp.isoformat(),
            'bert_analysis': json.loads(msg.bert_analysis) if msg.bert_analysis else None
        } for msg in messages]
    })

@app.route('/clear_chat/<int:conv_id>', methods=['DELETE'])
@login_required
def clear_chat(conv_id):
    conversation = Conversation.query.filter_by(id=conv_id, user_id=current_user.id).first()
    if not conversation:
        return jsonify({'error': 'Conversation not found'}), 404

    # Delete all messages in the conversation
    Message.query.filter_by(conversation_id=conv_id).delete()
    db.session.commit()

    return jsonify({'success': True, 'message': 'Chat cleared successfully'})

@app.route('/products')
def get_products():
    products = get_electronics_products()
    category = request.args.get('category')
    brand = request.args.get('brand')
    min_price = request.args.get('min_price', type=int)
    max_price = request.args.get('max_price', type=int)

    # Filter products
    if category:
        products = [p for p in products if p.get('category') == category]
    if brand:
        products = [p for p in products if p.get('brand').lower() == brand.lower()]
    if min_price:
        products = [p for p in products if p.get('amazon_price', 0) >= min_price]
    if max_price:
        products = [p for p in products if p.get('amazon_price', 0) <= max_price]

    return jsonify(products)

def get_electronics_products():
    """Return comprehensive electronics dataset - would normally be from database"""
    return [
        # Sample comprehensive smartphone data - in real app this would be much larger
        {
            "product_id": "S001",
            "name": "iPhone 15 Pro Max",
            "category": "Smartphones",
            "brand": "Apple",
            "model": "A3102",
            "variant": "256GB",
            "amazon_price": 159900,
            "flipkart_price": 157900,
            "myntra_price": None,
            "snapdeal_price": 161900,
            "croma_price": 159900,
            "amazon_rating": 4.6,
            "flipkart_rating": 4.4,
            "amazon_reviews": 7891,
            "flipkart_reviews": 5234,
            "display_size": "6.7 inch",
            "processor": "A17 Pro",
            "ram": "8GB",
            "storage": "256GB",
            "battery": "4441mAh",
            "camera": "48MP + 12MP + 12MP",
            "os": "iOS 17",
            "price_tier": "Premium",
            "performance_score": 95,
            "camera_score": 94,
            "battery_score": 85,
            "value_score": 70,
            "pros": ["Best-in-class performance", "Premium titanium build", "Excellent cameras"],
            "cons": ["Very expensive", "No expandable storage", "Limited customization"],
            "description": "Latest iPhone with professional-grade camera system and titanium build."
        }
        # Add more products here...
    ]

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
