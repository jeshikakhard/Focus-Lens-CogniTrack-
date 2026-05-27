import os
import time
import json
from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
import jwt
from werkzeug.security import generate_password_hash, check_password_hash
import numpy as np

# Try importing sklearn dependencies for the ML engine
try:
    from sklearn.linear_model import LinearRegression
    from sklearn.tree import DecisionTreeClassifier
    HAS_ML = True
except ImportError:
    HAS_ML = False

app = Flask(__name__)
CORS(app)

# Database configuration (SQLite inside workspace instance folder)
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = f"sqlite:///{os.path.join(BASE_DIR, 'cognitrack.db')}"
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = 'cognitrack_secret_key_2026'

db = SQLAlchemy(app)

# ── DATABASE MODELS ───────────────────────────────────────────────────

class User(db.Model):
    __tablename__ = 'users'
    email = db.Column(db.String(120), primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    goal = db.Column(db.String(50), nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), default='member')
    created_at = db.Column(db.Float, default=time.time)
    last_active = db.Column(db.Float, default=time.time)

class SessionLog(db.Model):
    __tablename__ = 'sessions'
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), nullable=False)
    date = db.Column(db.String(50), nullable=False)
    app = db.Column(db.String(100), nullable=False)
    cat = db.Column(db.String(50), nullable=False)
    mins = db.Column(db.Integer, nullable=False)

class TestResult(db.Model):
    __tablename__ = 'test_results'
    id = db.Column(db.String(100), primary_key=True)
    email = db.Column(db.String(120), nullable=False)
    test_type = db.Column(db.String(50), nullable=False)
    score = db.Column(db.Integer, nullable=False)
    accuracy = db.Column(db.Integer, nullable=False)
    reaction_ms = db.Column(db.Integer, nullable=True)
    duration = db.Column(db.Integer, nullable=False)
    correct = db.Column(db.Integer, default=0)
    wrong = db.Column(db.Integer, default=0)
    timestamp = db.Column(db.Float, nullable=False)
    details = db.Column(db.Text, default='{}') # JSON string

class Goal(db.Model):
    __tablename__ = 'goals'
    id = db.Column(db.String(100), primary_key=True)
    email = db.Column(db.String(120), nullable=False)
    type = db.Column(db.String(50), nullable=False)
    name = db.Column(db.String(200), nullable=False)
    target = db.Column(db.Integer, nullable=False)
    progress = db.Column(db.Integer, nullable=False)

class WebActivity(db.Model):
    __tablename__ = 'web_activity'
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), nullable=False)
    host = db.Column(db.String(200), nullable=False)
    title = db.Column(db.String(300), nullable=True)
    duration = db.Column(db.Integer, nullable=False)
    cat = db.Column(db.String(50), nullable=False)
    timestamp = db.Column(db.Float, nullable=False)

class ContentHistory(db.Model):
    __tablename__ = 'content_history'
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), nullable=False)
    title = db.Column(db.String(300), nullable=False)
    platform = db.Column(db.String(50), nullable=False)
    score = db.Column(db.Integer, nullable=False)
    cat = db.Column(db.String(50), nullable=False)
    timestamp = db.Column(db.Float, nullable=False)

# ── JWT MIDDLEWARE helper ─────────────────────────────────────────────

def get_token_user():
    auth_header = request.headers.get('Authorization')
    if not auth_header or not auth_header.startswith('Bearer '):
        return None
    token = auth_header.split(" ")[1]
    try:
        data = jwt.decode(token, app.config['SECRET_KEY'], algorithms=["HS256"])
        return data['email']
    except Exception:
        return None

# ── AUTHENTICATION APIS ───────────────────────────────────────────────

@app.route('/api/auth/register', methods=['POST'])
def register():
    data = request.get_json() or {}
    email = data.get('email', '').strip().lower()
    name = data.get('name', '').strip()
    passw = data.get('password')
    goal = data.get('goal', 'working')

    if not email or not name or not passw:
        return jsonify({'error': 'Missing required fields'}), 400

    if User.query.get(email):
        return jsonify({'error': 'User already exists'}), 409

    role = 'admin' if email in ['admin@cognitrack.app', 'demo@cognitrack.app'] else 'member'
    pw_hash = generate_password_hash(passw)

    user = User(email=email, name=name, goal=goal, password_hash=pw_hash, role=role)
    db.session.add(user)
    db.session.commit()

    token = jwt.encode({'email': email, 'exp': time.time() + 86400 * 7}, app.config['SECRET_KEY'], algorithm="HS256")
    return jsonify({
        'token': token,
        'user': {
            'email': user.email,
            'name': user.name,
            'goal': user.goal,
            'role': user.role
        }
    }), 201

@app.route('/api/auth/login', methods=['POST'])
def login():
    data = request.get_json() or {}
    email = data.get('email', '').strip().lower()
    passw = data.get('password')

    if not email or not passw:
        return jsonify({'error': 'Missing email or password'}), 400

    user = User.query.get(email)
    if not user or not check_password_hash(user.password_hash, passw):
        return jsonify({'error': 'Invalid email or password'}), 401

    user.last_active = time.time()
    db.session.commit()

    token = jwt.encode({'email': email, 'exp': time.time() + 86400 * 7}, app.config['SECRET_KEY'], algorithm="HS256")
    return jsonify({
        'token': token,
        'user': {
            'email': user.email,
            'name': user.name,
            'goal': user.goal,
            'role': user.role
        }
    })

# ── DATA SYNC API ─────────────────────────────────────────────────────

@app.route('/api/sync', methods=['POST'])
def sync_data():
    email = get_token_user()
    if not email:
        return jsonify({'error': 'Unauthorized'}), 401

    payload = request.get_json() or {}
    
    # 1. Sync Sessions
    sessions = payload.get('sessions', [])
    for s in sessions:
        # Check if exists
        exists = SessionLog.query.filter_by(
            email=email, date=s['date'], app=s['app'], cat=s['cat']
        ).first()
        if exists:
            exists.mins = max(exists.mins, s['mins']) # Merge highest duration
        else:
            db.session.add(SessionLog(email=email, date=s['date'], app=s['app'], cat=s['cat'], mins=s['mins']))

    # 2. Sync Test Results
    test_results = payload.get('testResults', [])
    for tr in test_results:
        # Client generated ID is unique
        exists = TestResult.query.get(tr['id'])
        if not exists:
            db.session.add(TestResult(
                id=tr['id'], email=email, test_type=tr['testType'],
                score=tr['score'], accuracy=tr['accuracy'],
                reaction_ms=tr.get('reactionMs'), duration=tr['duration'],
                correct=tr.get('correct', 0), wrong=tr.get('wrong', 0),
                timestamp=tr['timestamp'], details=json.dumps(tr.get('details', {}))
            ))

    # 3. Sync Goals
    goals = payload.get('goals', [])
    for g in goals:
        exists = Goal.query.get(g['id'])
        if exists:
            exists.progress = max(exists.progress, g['progress']) # Take highest progress
        else:
            db.session.add(Goal(id=g['id'], email=email, type=g['type'], name=g['name'], target=g['target'], progress=g['progress']))

    # 4. Sync Web Activity
    web_activity = payload.get('webActivity', [])
    for w in web_activity:
        # Check by timestamp and host to avoid duplicates
        exists = WebActivity.query.filter_by(email=email, timestamp=w['time'], host=w['host']).first()
        if not exists:
            db.session.add(WebActivity(
                email=email, host=w['host'], title=w.get('title'),
                duration=w['duration'], cat=w['cat'], timestamp=w['time']
            ))

    # 5. Sync Content History
    content_history = payload.get('contentHistory', [])
    for c in content_history:
        exists = ContentHistory.query.filter_by(email=email, timestamp=c['time'], title=c['title']).first()
        if not exists:
            db.session.add(ContentHistory(
                email=email, title=c['title'], platform=c['platform'],
                score=c['score'], cat=c['cat'], timestamp=c['time']
            ))

    db.session.commit()

    # Now query the updated values from database to sync back to client
    db_sessions = SessionLog.query.filter_by(email=email).all()
    db_tests = TestResult.query.filter_by(email=email).all()
    db_goals = Goal.query.filter_by(email=email).all()
    db_web = WebActivity.query.filter_by(email=email).all()
    db_content = ContentHistory.query.filter_by(email=email).all()

    # Get app usage aggregated
    app_usage = {}
    for s in db_sessions:
        if s.app not in app_usage:
            app_usage[s.app] = []
        app_usage[s.app].append({'date': s.date, 'mins': s.mins})

    return jsonify({
        'sessions': [{'date': s.date, 'app': s.app, 'cat': s.cat, 'mins': s.mins} for s in db_sessions],
        'appUsage': app_usage,
        'testResults': [{
            'id': tr.id, 'userId': tr.email, 'testType': tr.test_type,
            'score': tr.score, 'accuracy': tr.accuracy, 'reactionMs': tr.reaction_ms,
            'duration': tr.duration, 'correct': tr.correct, 'wrong': tr.wrong,
            'timestamp': tr.timestamp, 'details': json.loads(tr.details)
        } for tr in db_tests],
        'goals': [{
            'id': g.id, 'type': g.type, 'name': g.name, 'target': g.target, 'progress': g.progress
        } for g in db_goals],
        'webActivity': [{
            'host': w.host, 'title': w.title, 'duration': w.duration, 'cat': w.cat, 'time': w.timestamp
        } for w in db_web],
        'contentHistory': [{
            'title': c.title, 'platform': c.platform, 'score': c.score, 'cat': c.cat, 'time': c.timestamp
        } for c in db_content]
    })

# ── SCIKIT-LEARN MACHINE LEARNING ENGINE ──────────────────────────────

@app.route('/api/analytics/ml_insights', methods=['GET'])
def ml_insights():
    email = get_token_user()
    if not email:
        return jsonify({'error': 'Unauthorized'}), 401

    if not HAS_ML:
        return jsonify({'error': 'Scikit-learn backend is not loaded on host'}), 500

    # Fetch User's Data
    test_records = TestResult.query.filter_by(email=email).order_by(TestResult.timestamp.asc()).all()
    session_records = SessionLog.query.filter_by(email=email).all()

    # 1. Linear Regression Score Projection
    trend_slope = 0.0
    projected_scores = []
    
    if len(test_records) >= 3:
        X = np.array(range(len(test_records))).reshape(-1, 1)
        y = np.array([tr.score for tr in test_records])
        
        model = LinearRegression()
        model.fit(X, y)
        
        trend_slope = float(model.coef_[0])
        
        # Predict next 3 sessions
        next_indices = np.array([len(test_records), len(test_records)+1, len(test_records)+2]).reshape(-1, 1)
        projected = model.predict(next_indices)
        projected_scores = [int(np.clip(p, 0, 100)) for p in projected]
    else:
        # Fallback if insufficient data
        trend_slope = 0.0
        projected_scores = []

    # 2. Decision Tree Fatigue Classifier
    # Synthesize small training set to ensure robustness against cold-start & fit errors
    # Features: [hour_of_day, productive_mins_today, distraction_mins_today, count_of_tests_today]
    # Class: Fatigue (0 = Low, 1 = Moderate, 2 = High)
    
    # Synthetic samples showing clear patterns:
    # morning + low screen time = low fatigue (0)
    # evening + high distraction + high tests = high fatigue (2)
    # mid day + moderate work = moderate fatigue (1)
    synthetic_X = [
        [9, 0, 0, 1], [10, 60, 10, 1], [11, 120, 0, 2], [9, 30, 0, 1], [10, 90, 5, 2], # Low
        [13, 180, 20, 2], [14, 240, 45, 1], [15, 120, 60, 3], [12, 120, 20, 1], [16, 200, 15, 2], # Moderate
        [20, 360, 120, 4], [22, 420, 60, 5], [23, 240, 180, 3], [19, 300, 100, 4], [21, 480, 90, 6] # High
    ]
    synthetic_y = [0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 2, 2, 2, 2, 2]

    # Add user's real today data if available to reinforce the tree
    user_X, user_y = [], []
    today = time.strftime('%a %b %d %Y') # Matches js .toDateString()
    today_sessions = [s for s in session_records if s.date == today]
    today_tests = [tr for tr in test_records if time.strftime('%a %b %d %Y', time.localtime(tr.timestamp)) == today]
    
    prod_mins = sum(s.mins for s in today_sessions if s.cat == 'productive')
    dist_mins = sum(s.mins for s in today_sessions if s.cat == 'distraction')
    test_count = len(today_tests)
    current_hour = time.localtime().tm_hour

    # Standard rule labels for training inputs
    for tr in test_records:
        h = time.localtime(tr.timestamp).tm_hour
        # calculate fatigue label for training based on heuristic drop
        # score drop -> fatigue
        # we can label some points to train the DT
        tr_date = time.strftime('%a %b %d %Y', time.localtime(tr.timestamp))
        sess_on_day = [s for s in session_records if s.date == tr_date]
        day_prod = sum(s.mins for s in sess_on_day if s.cat == 'productive')
        day_dist = sum(s.mins for s in sess_on_day if s.cat == 'distraction')
        
        lbl = 0
        if day_prod > 240 or h > 20:
            lbl = 2
        elif day_prod > 120 or h > 15:
            lbl = 1
        user_X.append([h, day_prod, day_dist, len([t for t in test_records if time.strftime('%a %b %d %Y', time.localtime(t.timestamp)) == tr_date])])
        user_y.append(lbl)

    # Train Classifier
    dt_X = synthetic_X + user_X
    dt_y = synthetic_y + user_y
    
    clf = DecisionTreeClassifier(max_depth=3)
    clf.fit(dt_X, dt_y)
    
    # Predict user's current state
    current_features = [current_hour, prod_mins, dist_mins, test_count]
    predicted_class = int(clf.predict([current_features])[0])
    
    # Estimate fatigue percentage based on heuristics inside the model
    # Class 0: 0-35%, Class 1: 36-70%, Class 2: 71-100%
    fatigue_label = 'Low Fatigue'
    fatigue_pct = 15
    if predicted_class == 1:
        fatigue_label = 'Moderate Fatigue'
        fatigue_pct = 50
    elif predicted_class == 2:
        fatigue_label = 'High Fatigue'
        fatigue_pct = 85

    return jsonify({
        'engine': 'Scikit-Learn Decision Support',
        'trend': {
            'slope': trend_slope,
            'direction': 'improving' if trend_slope > 0.5 else 'declining' if trend_slope < -0.5 else 'stable',
            'projectedScores': projected_scores
        },
        'classifier': {
            'predictedClass': predicted_class,
            'label': fatigue_label,
            'probabilityPct': fatigue_pct,
            'featuresEvaluated': {
                'hourOfDay': current_hour,
                'productiveMins': prod_mins,
                'distractionMins': dist_mins,
                'testCount': test_count
            }
        }
    })

# ── INIT DATABASE ─────────────────────────────────────────────────────

def seed_database():
    if not User.query.get('demo@cognitrack.app'):
        demo_user = User(
            email='demo@cognitrack.app',
            name='Alex Demo',
            goal='studying',
            password_hash=generate_password_hash('demo123'),
            role='admin'
        )
        db.session.add(demo_user)
    if not User.query.get('admin@cognitrack.app'):
        admin_user = User(
            email='admin@cognitrack.app',
            name='Admin User',
            goal='working',
            password_hash=generate_password_hash('admin123'),
            role='admin'
        )
        db.session.add(admin_user)
    if not User.query.get('jane@example.com'):
        jane_user = User(
            email='jane@example.com',
            name='Jane Smith',
            goal='working',
            password_hash=generate_password_hash('jane123'),
            role='member'
        )
        db.session.add(jane_user)
    db.session.commit()

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        seed_database()
    # Run locally on 5000
    app.run(host='0.0.0.0', port=5000, debug=True)
