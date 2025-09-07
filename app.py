from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
import json
import os
from datetime import datetime
import markdown
from markdown.extensions import codehilite
import uuid

app = Flask(__name__)
app.secret_key = 'your-secret-key-change-in-production'

# Configure markdown with extensions
md = markdown.Markdown(extensions=['codehilite', 'fenced_code', 'tables', 'toc'])

# Blog data file
BLOG_FILE = 'blogs.json'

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

def get_blog_by_id(blog_id):
    """Get a specific blog by ID"""
    blogs = load_blogs()
    for blog in blogs:
        if blog['id'] == blog_id:
            return blog
    return None

@app.route('/')
def index():
    """Home page showing all blogs"""
    blogs = load_blogs()
    
    # Sort blogs by date (newest first)
    blogs.sort(key=lambda x: x['created_at'], reverse=True)
    
    # Process markdown for preview (first 200 chars)
    for blog in blogs:
        blog['content_preview'] = md.convert(blog['content'][:200] + '...' if len(blog['content']) > 200 else blog['content'])
        blog['content_preview'] = blog['content_preview'].replace('<p>', '').replace('</p>', '')
    
    return render_template('index.html', blogs=blogs)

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
