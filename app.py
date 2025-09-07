from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session, abort
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import json
import os
from datetime import datetime, timedelta
import markdown
from markdown.extensions import codehilite
import uuid
import bcrypt
from slugify import slugify
import bleach
from PIL import Image
import shutil

app = Flask(__name__)
app.secret_key = 'your-super-secret-key-change-in-production-2024'

# Flask-Login setup
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Please log in to access this page.'
login_manager.login_message_category = 'info'

# Configure markdown with extensions
md = markdown.Markdown(extensions=['codehilite', 'fenced_code', 'tables', 'toc', 'nl2br'])

# File paths
BLOG_FILE = 'blogs.json'
USERS_FILE = 'users.json'
COMMENTS_FILE = 'comments.json'
ANALYTICS_FILE = 'analytics.json'
CATEGORIES_FILE = 'categories.json'
THEMES_FILE = 'themes.json'
UPLOAD_FOLDER = 'static/uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp', 'svg'}

# Ensure upload directory exists
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs('static/uploads/avatars', exist_ok=True)
os.makedirs('static/uploads/posts', exist_ok=True)

# User class for Flask-Login
class User(UserMixin):
    def __init__(self, id, username, email, password_hash, role='user', profile=None):
        self.id = id
        self.username = username
        self.email = email
        self.password_hash = password_hash
        self.role = role
        self.profile = profile or {}
        self.is_active = True
    
    def check_password(self, password):
        return bcrypt.checkpw(password.encode('utf-8'), self.password_hash.encode('utf-8'))
    
    def is_admin(self):
        return self.role == 'admin'
    
    def is_editor(self):
        return self.role in ['admin', 'editor']

@login_manager.user_loader
def load_user(user_id):
    users = load_users()
    for user_data in users:
        if user_data['id'] == user_id:
            return User(**user_data)
    return None

# Data loading functions
def load_blogs():
    """Load blogs from JSON file"""
    if not os.path.exists(BLOG_FILE):
        return []
    
    try:
        with open(BLOG_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (json.JSONDecodeError, FileNotFoundError):
        return []

def save_blogs(blogs):
    """Save blogs to JSON file"""
    with open(BLOG_FILE, 'w', encoding='utf-8') as f:
        json.dump(blogs, f, indent=2, ensure_ascii=False)

def load_users():
    """Load users from JSON file"""
    if not os.path.exists(USERS_FILE):
        return []
    
    try:
        with open(USERS_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (json.JSONDecodeError, FileNotFoundError):
        return []

def save_users(users):
    """Save users to JSON file"""
    with open(USERS_FILE, 'w', encoding='utf-8') as f:
        json.dump(users, f, indent=2, ensure_ascii=False)

def load_comments():
    """Load comments from JSON file"""
    if not os.path.exists(COMMENTS_FILE):
        return []
    
    try:
        with open(COMMENTS_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (json.JSONDecodeError, FileNotFoundError):
        return []

def save_comments(comments):
    """Save comments to JSON file"""
    with open(COMMENTS_FILE, 'w', encoding='utf-8') as f:
        json.dump(comments, f, indent=2, ensure_ascii=False)

def load_categories():
    """Load categories from JSON file"""
    if not os.path.exists(CATEGORIES_FILE):
        return []
    
    try:
        with open(CATEGORIES_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (json.JSONDecodeError, FileNotFoundError):
        return []

def save_categories(categories):
    """Save categories to JSON file"""
    with open(CATEGORIES_FILE, 'w', encoding='utf-8') as f:
        json.dump(categories, f, indent=2, ensure_ascii=False)

def load_analytics():
    """Load analytics from JSON file"""
    if not os.path.exists(ANALYTICS_FILE):
        return {}
    
    try:
        with open(ANALYTICS_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (json.JSONDecodeError, FileNotFoundError):
        return {}

def save_analytics(analytics):
    """Save analytics to JSON file"""
    with open(ANALYTICS_FILE, 'w', encoding='utf-8') as f:
        json.dump(analytics, f, indent=2, ensure_ascii=False)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def get_blog_by_id(blog_id):
    """Get a specific blog by ID"""
    blogs = load_blogs()
    for blog in blogs:
        if blog['id'] == blog_id:
            return blog
    return None

def get_user_by_username(username):
    """Get user by username"""
    users = load_users()
    for user_data in users:
        if user_data['username'] == username:
            return User(**user_data)
    return None

def get_user_by_email(email):
    """Get user by email"""
    users = load_users()
    for user_data in users:
        if user_data['email'] == email:
            return User(**user_data)
    return None

def track_view(blog_id):
    """Track blog post view"""
    analytics = load_analytics()
    if 'views' not in analytics:
        analytics['views'] = {}
    
    if blog_id not in analytics['views']:
        analytics['views'][blog_id] = 0
    
    analytics['views'][blog_id] += 1
    save_analytics(analytics)

def get_post_views(blog_id):
    """Get view count for a blog post"""
    analytics = load_analytics()
    return analytics.get('views', {}).get(blog_id, 0)

# Initialize default admin user and categories
def initialize_defaults():
    """Initialize default admin user and categories if they don't exist"""
    users = load_users()
    if not users:
        # Create default admin user
        admin_hash = bcrypt.hashpw('admin123'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        default_admin = {
            'id': str(uuid.uuid4()),
            'username': 'admin',
            'email': 'admin@modernblog.com',
            'password_hash': admin_hash,
            'role': 'admin',
            'profile': {
                'display_name': 'Administrator',
                'bio': 'Blog administrator',
                'avatar': None,
                'social_links': {},
                'created_at': datetime.now().isoformat()
            }
        }
        users.append(default_admin)
        save_users(users)
    
    # Initialize default categories
    categories = load_categories()
    if not categories:
        default_categories = [
            {'id': str(uuid.uuid4()), 'name': 'Technology', 'slug': 'technology', 'description': 'Tech-related posts', 'color': '#6366f1'},
            {'id': str(uuid.uuid4()), 'name': 'Lifestyle', 'slug': 'lifestyle', 'description': 'Lifestyle and personal posts', 'color': '#ec4899'},
            {'id': str(uuid.uuid4()), 'name': 'Tutorial', 'slug': 'tutorial', 'description': 'How-to guides and tutorials', 'color': '#10b981'},
            {'id': str(uuid.uuid4()), 'name': 'News', 'slug': 'news', 'description': 'Latest news and updates', 'color': '#f59e0b'}
        ]
        save_categories(default_categories)

# Initialize on startup
initialize_defaults()

# Authentication Routes
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '').strip()
        confirm_password = request.form.get('confirm_password', '').strip()
        
        # Validation
        if not username or not email or not password:
            flash('All fields are required!', 'error')
            return render_template('auth/register.html')
        
        if len(username) < 3:
            flash('Username must be at least 3 characters long!', 'error')
            return render_template('auth/register.html')
        
        if len(password) < 6:
            flash('Password must be at least 6 characters long!', 'error')
            return render_template('auth/register.html')
        
        if password != confirm_password:
            flash('Passwords do not match!', 'error')
            return render_template('auth/register.html')
        
        # Check if user exists
        if get_user_by_username(username):
            flash('Username already exists!', 'error')
            return render_template('auth/register.html')
        
        if get_user_by_email(email):
            flash('Email already registered!', 'error')
            return render_template('auth/register.html')
        
        # Create new user
        password_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        new_user_data = {
            'id': str(uuid.uuid4()),
            'username': username,
            'email': email,
            'password_hash': password_hash,
            'role': 'user',
            'profile': {
                'display_name': username,
                'bio': '',
                'avatar': None,
                'social_links': {},
                'created_at': datetime.now().isoformat()
            }
        }
        
        users = load_users()
        users.append(new_user_data)
        save_users(users)
        
        flash('Registration successful! Please log in.', 'success')
        return redirect(url_for('login'))
    
    return render_template('auth/register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        remember = bool(request.form.get('remember'))
        
        if not username or not password:
            flash('Please enter both username and password!', 'error')
            return render_template('auth/login.html')
        
        user = get_user_by_username(username) or get_user_by_email(username)
        
        if user and user.check_password(password):
            login_user(user, remember=remember)
            next_page = request.args.get('next')
            flash(f'Welcome back, {user.username}!', 'success')
            return redirect(next_page) if next_page else redirect(url_for('index'))
        else:
            flash('Invalid username/email or password!', 'error')
    
    return render_template('auth/login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out successfully!', 'info')
    return redirect(url_for('index'))

@app.route('/profile')
@login_required
def profile():
    return render_template('auth/profile.html', user=current_user)

@app.route('/profile/edit', methods=['GET', 'POST'])
@login_required
def edit_profile():
    if request.method == 'POST':
        display_name = request.form.get('display_name', '').strip()
        bio = request.form.get('bio', '').strip()
        website = request.form.get('website', '').strip()
        twitter = request.form.get('twitter', '').strip()
        github = request.form.get('github', '').strip()
        linkedin = request.form.get('linkedin', '').strip()
        
        # Handle avatar upload
        avatar_filename = None
        if 'avatar' in request.files:
            file = request.files['avatar']
            if file and file.filename and allowed_file(file.filename):
                filename = secure_filename(f"{current_user.id}_{file.filename}")
                filepath = os.path.join('static/uploads/avatars', filename)
                
                # Resize and save image
                try:
                    image = Image.open(file.stream)
                    image = image.resize((200, 200), Image.Resampling.LANCZOS)
                    image.save(filepath)
                    avatar_filename = f'uploads/avatars/{filename}'
                except Exception as e:
                    flash('Error processing avatar image!', 'error')
                    return render_template('auth/edit_profile.html', user=current_user)
        
        # Update user profile
        users = load_users()
        for i, user_data in enumerate(users):
            if user_data['id'] == current_user.id:
                users[i]['profile'].update({
                    'display_name': display_name or current_user.username,
                    'bio': bio,
                    'social_links': {
                        'website': website,
                        'twitter': twitter,
                        'github': github,
                        'linkedin': linkedin
                    }
                })
                if avatar_filename:
                    users[i]['profile']['avatar'] = avatar_filename
                break
        
        save_users(users)
        flash('Profile updated successfully!', 'success')
        return redirect(url_for('profile'))
    
    return render_template('auth/edit_profile.html', user=current_user)

@app.route('/')
def index():
    """Home page showing all blogs with enhanced features"""
    blogs = load_blogs()
    categories = load_categories()
    
    # Filter by category
    category_filter = request.args.get('category')
    if category_filter:
        blogs = [blog for blog in blogs if blog.get('category') == category_filter]
    
    # Sort blogs by date (newest first)
    blogs.sort(key=lambda x: x['created_at'], reverse=True)
    
    # Process markdown for preview and add user info
    users = load_users()
    user_dict = {user['id']: user for user in users}
    
    for blog in blogs:
        blog['content_preview'] = md.convert(blog['content'][:200] + '...' if len(blog['content']) > 200 else blog['content'])
        blog['content_preview'] = blog['content_preview'].replace('<p>', '').replace('</p>', '')
        blog['view_count'] = get_post_views(blog['id'])
        
        # Add author info
        author_id = blog.get('author_id')
        if author_id and author_id in user_dict:
            blog['author_info'] = user_dict[author_id]
        
        # Add category info
        if blog.get('category'):
            cat = next((c for c in categories if c['slug'] == blog['category']), None)
            blog['category_info'] = cat
    
    # Get popular posts for sidebar
    analytics = load_analytics()
    popular_posts = []
    if 'views' in analytics:
        sorted_views = sorted(analytics['views'].items(), key=lambda x: x[1], reverse=True)[:5]
        for post_id, views in sorted_views:
            post = get_blog_by_id(post_id)
            if post:
                post['view_count'] = views
                popular_posts.append(post)
    
    return render_template('index.html', blogs=blogs, categories=categories, 
                         popular_posts=popular_posts, current_category=category_filter)

@app.route('/blog/<blog_id>')
def blog_detail(blog_id):
    """Display a specific blog post"""
    blog = get_blog_by_id(blog_id)
    if not blog:
        flash('Blog post not found!', 'error')
        return redirect(url_for('index'))
    
    # Convert markdown to HTML
    blog['content_html'] = md.convert(blog['content'])
    
    return render_template('blog_detail.html', blog=blog)

@app.route('/new', methods=['GET', 'POST'])
def new_blog():
    """Create a new blog post"""
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        content = request.form.get('content', '').strip()
        author = request.form.get('author', 'Anonymous').strip()
        tags = request.form.get('tags', '').strip()
        
        if not title or not content:
            flash('Title and content are required!', 'error')
            return render_template('new_blog.html')
        
        # Process tags
        tag_list = [tag.strip() for tag in tags.split(',') if tag.strip()] if tags else []
        
        # Create new blog post
        blog = {
            'id': str(uuid.uuid4()),
            'title': title,
            'content': content,
            'author': author,
            'tags': tag_list,
            'created_at': datetime.now().isoformat(),
            'updated_at': datetime.now().isoformat()
        }
        
        # Load existing blogs and add new one
        blogs = load_blogs()
        blogs.append(blog)
        save_blogs(blogs)
        
        flash('Blog post created successfully!', 'success')
        return redirect(url_for('blog_detail', blog_id=blog['id']))
    
    return render_template('new_blog.html')

@app.route('/edit/<blog_id>', methods=['GET', 'POST'])
def edit_blog(blog_id):
    """Edit an existing blog post"""
    blog = get_blog_by_id(blog_id)
    if not blog:
        flash('Blog post not found!', 'error')
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        content = request.form.get('content', '').strip()
        author = request.form.get('author', 'Anonymous').strip()
        tags = request.form.get('tags', '').strip()
        
        if not title or not content:
            flash('Title and content are required!', 'error')
            return render_template('edit_blog.html', blog=blog)
        
        # Process tags
        tag_list = [tag.strip() for tag in tags.split(',') if tag.strip()] if tags else []
        
        # Update blog post
        blogs = load_blogs()
        for i, b in enumerate(blogs):
            if b['id'] == blog_id:
                blogs[i].update({
                    'title': title,
                    'content': content,
                    'author': author,
                    'tags': tag_list,
                    'updated_at': datetime.now().isoformat()
                })
                break
        
        save_blogs(blogs)
        flash('Blog post updated successfully!', 'success')
        return redirect(url_for('blog_detail', blog_id=blog_id))
    
    # Convert tags list to comma-separated string for form
    blog['tags_str'] = ', '.join(blog.get('tags', []))
    return render_template('edit_blog.html', blog=blog)

@app.route('/delete/<blog_id>', methods=['POST'])
def delete_blog(blog_id):
    """Delete a blog post"""
    blogs = load_blogs()
    blogs = [blog for blog in blogs if blog['id'] != blog_id]
    save_blogs(blogs)
    
    flash('Blog post deleted successfully!', 'success')
    return redirect(url_for('index'))

@app.route('/preview', methods=['POST'])
def preview_markdown():
    """API endpoint to preview markdown content"""
    content = request.json.get('content', '')
    html = md.convert(content)
    return jsonify({'html': html})

@app.route('/search')
def search():
    """Search blog posts"""
    query = request.args.get('q', '').strip().lower()
    if not query:
        return redirect(url_for('index'))
    
    blogs = load_blogs()
    filtered_blogs = []
    
    for blog in blogs:
        # Search in title, content, author, and tags
        if (query in blog['title'].lower() or 
            query in blog['content'].lower() or 
            query in blog['author'].lower() or 
            any(query in tag.lower() for tag in blog.get('tags', []))):
            
            # Add preview
            blog['content_preview'] = md.convert(blog['content'][:200] + '...' if len(blog['content']) > 200 else blog['content'])
            blog['content_preview'] = blog['content_preview'].replace('<p>', '').replace('</p>', '')
            filtered_blogs.append(blog)
    
    # Sort by date (newest first)
    filtered_blogs.sort(key=lambda x: x['created_at'], reverse=True)
    
    return render_template('search_results.html', blogs=filtered_blogs, query=query)

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
