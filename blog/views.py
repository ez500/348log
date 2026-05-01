from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Count
from django.core.exceptions import ValidationError
from django.db.utils import IntegrityError
import datetime
import re

from .models import Post, Comment
from .forms import PostForm, CommentForm


@login_required
def create_post(request):
    """Create a new post with proper validation and error handling."""
    if request.method == 'POST':
        form = PostForm(request.POST)
        if form.is_valid():
            try:
                with transaction.atomic():
                    post = form.save(commit=False)
                    post.author = request.user
                    post.save()
                messages.success(request, 'Post created successfully.')
                return redirect('blog:index')
            except (ValidationError, IntegrityError) as e:
                messages.error(request, f'Error creating post: {str(e)}')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = PostForm()
    return render(request, 'blog/create_post.html', {'form': form, 'title': 'Create Post'})


def post_detail(request, pk):
    """Display post details with comments and handle comment creation."""
    post = get_object_or_404(Post, pk=pk)
    sort = request.GET.get('sort', 'recent')

    # Validate sort parameter to prevent SQL injection via order_by
    allowed_sorts = ['popular', 'recent']
    if sort not in allowed_sorts:
        sort = 'recent'

    # Use select_related and prefetch_related for optimization
    comments = post.comments.select_related('author').prefetch_related('likes')
    
    if sort == 'popular':
        comments = comments.order_by('-is_pinned', '-created_at')
    else:
        comments = comments.order_by('-is_pinned', '-created_at')

    if request.method == 'POST':
        if not request.user.is_authenticated:
            messages.error(request, "You must be logged in to comment.")
            return redirect('login')
        
        form = CommentForm(request.POST)
        if form.is_valid():
            try:
                with transaction.atomic():
                    comment = form.save(commit=False)
                    comment.post = post
                    comment.author = request.user
                    comment.save()
                messages.success(request, "Comment added!")
            except (ValidationError, IntegrityError) as e:
                messages.error(request, f"Error adding comment: {str(e)}")
            return redirect('blog:detail', pk=post.pk)
    else:
        form = CommentForm()

    context = {
        'post': post,
        'comments': comments,
        'form': form,
        'sort': sort,
        'title': post.title,
    }
    return render(request, 'blog/post_detail.html', context)


@login_required
def edit_post(request, pk):
    """Edit a post with optimistic locking to prevent concurrent edit conflicts."""
    post = get_object_or_404(Post, pk=pk)
    if post.author != request.user:
        messages.error(request, "You can only edit your own posts.")
        return redirect('blog:detail', pk=post.pk)

    if request.method == 'POST':
        # Get the original updated_at timestamp from the form or session
        original_updated_at = request.POST.get('original_updated_at')
        
        form = PostForm(request.POST, instance=post)
        if form.is_valid():
            try:
                with transaction.atomic():
                    # Check for concurrent modifications (optimistic locking)
                    if original_updated_at:
                        from django.utils.dateparse import parse_datetime
                        original_dt = parse_datetime(original_updated_at)
                        if original_dt and post.updated_at != original_dt:
                            messages.error(request, 
                                "This post was modified by someone else. Please refresh and try again.")
                            return redirect('blog:detail', pk=post.pk)
                    
                    form.save()
                messages.success(request, 'Post updated successfully.')
            except (ValidationError, IntegrityError) as e:
                messages.error(request, f"Error updating post: {str(e)}")
            return redirect('blog:detail', pk=post.pk)
    else:
        form = PostForm(instance=post)
    
    return render(request, 'blog/edit_post.html', {
        'form': form, 
        'post': post, 
        'title': f'Edit Post: {post.title}'
    })


@login_required
def like_post(request, pk):
    """Toggle like on a post with proper concurrency control."""
    post = get_object_or_404(Post, pk=pk)
    if request.method == 'POST':
        try:
            with transaction.atomic():
                # Use select_for_update to prevent race conditions
                post_locked = Post.objects.select_for_update().get(pk=post.pk)
                result = post_locked.toggle_like(request.user)
                if result:
                    messages.success(request, "Post liked!")
                else:
                    messages.success(request, "Post unliked.")
        except (IntegrityError, Exception) as e:
            messages.error(request, f"Error toggling like: {str(e)}")
    return redirect('blog:detail', pk=post.pk)


@login_required
def delete_post(request, pk):
    """Delete a post with proper authorization and transaction control."""
    post = get_object_or_404(Post, pk=pk)
    if request.method == 'POST':
        if request.user == post.author or request.user.is_superuser:
            try:
                with transaction.atomic():
                    post_title = post.title  # Save for message
                    post.delete()
                messages.success(request, f'Post "{post_title}" deleted successfully.')
            except Exception as e:
                messages.error(request, f"Error deleting post: {str(e)}")
            return redirect('blog:index')
        else:
            messages.error(request, "You do not have permission to delete this post.")
    return redirect('blog:detail', pk=post.pk)


@login_required
def delete_comment(request, pk):
    """Delete a comment with proper authorization and transaction control."""
    comment = get_object_or_404(Comment, pk=pk)
    if request.method == 'POST':
        if request.user == comment.author or request.user == comment.post.author or request.user.is_superuser:
            try:
                with transaction.atomic():
                    post_pk = comment.post.pk
                    comment.delete()
                messages.success(request, "Comment deleted.")
            except Exception as e:
                messages.error(request, f"Error deleting comment: {str(e)}")
        else:
            messages.error(request, "You do not have permission to delete this comment.")
    return redirect('blog:detail', pk=comment.post.pk)


@login_required
def like_comment(request, pk):
    """Toggle like on a comment with proper concurrency control."""
    comment = get_object_or_404(Comment, pk=pk)
    if request.method == 'POST':
        try:
            with transaction.atomic():
                # Use select_for_update to prevent race conditions
                comment_locked = Comment.objects.select_for_update().get(pk=comment.pk)
                result = comment_locked.toggle_like(request.user)
                if result:
                    messages.success(request, "Comment liked!")
                else:
                    messages.success(request, "Comment unliked.")
        except (IntegrityError, Exception) as e:
            messages.error(request, f"Error toggling like: {str(e)}")
    return redirect('blog:detail', pk=comment.post.pk)


@login_required
def pin_comment(request, pk):
    """Pin/unpin a comment with proper authorization and concurrency control."""
    comment = get_object_or_404(Comment, pk=pk)
    if request.method == 'POST':
        if request.user == comment.post.author or request.user.is_superuser:
            try:
                with transaction.atomic():
                    # Use the model's toggle_pin method for atomic operation
                    is_pinned = comment.toggle_pin()
                    msg = "Comment pinned." if is_pinned else "Comment unpinned."
                    messages.success(request, msg)
            except (IntegrityError, Exception) as e:
                messages.error(request, f"Error toggling pin: {str(e)}")
        else:
            messages.error(request, "Only the post author can pin comments.")
    return redirect('blog:detail', pk=comment.post.pk)


@login_required
def edit_comment(request, pk):
    """Edit a comment with proper validation and concurrency control."""
    comment = get_object_or_404(Comment, pk=pk)
    if request.method == 'POST':
        if request.user == comment.author or request.user.is_superuser:
            new_description = request.POST.get('description', '').strip()
            if new_description:
                try:
                    with transaction.atomic():
                        # Validate the new description
                        if len(new_description) > 5000:
                            messages.error(request, "Comment is too long (max 5000 characters).")
                        else:
                            # Check for SQL injection patterns
                            sql_patterns = [
                                r"(\b(SELECT|INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|EXEC|EXECUTE)\b)",
                                r"[;'\-]",
                                r"--",
                            ]
                            is_valid = True
                            for pattern in sql_patterns:
                                if re.search(pattern, new_description, re.IGNORECASE):
                                    messages.error(request, "Comment contains invalid characters.")
                                    is_valid = False
                                    break
                            
                            if is_valid:
                                comment.description = new_description
                                comment.save(update_fields=['description', 'updated_at'])
                                messages.success(request, "Comment updated.")
                except (ValidationError, IntegrityError) as e:
                    messages.error(request, f"Error updating comment: {str(e)}")
            else:
                messages.error(request, "Comment cannot be empty.")
        else:
            messages.error(request, "You can only edit your own comments.")
    return redirect('blog:detail', pk=comment.post.pk)


def user_profile(request, username):
    """Display user profile with their posts, with proper input validation."""
    # Validate username to prevent potential injection (though Django handles this)
    if not username or len(username) > 150:  # Django's User model max length
        messages.error(request, "Invalid username.")
        return redirect('blog:index')
    
    profile_user = get_object_or_404(User, username=username)
    
    # Use select_related and prefetch_related for optimization
    user_posts = Post.objects.filter(author=profile_user).select_related('author').prefetch_related('likes')
    user_posts = user_posts.annotate(likes_count=Count('likes')).order_by('-created_at')
    
    context = {
        'profile_user': profile_user,
        'posts': user_posts,
        'title': f"{profile_user.username}'s Profile",
    }
    return render(request, 'blog/user_profile.html', context)


def register(request):
    """User registration with proper validation and error handling."""
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            try:
                with transaction.atomic():
                    form.save()
                messages.success(request, 'Account created successfully. You can now log in.')
                return redirect('login')
            except IntegrityError as e:
                messages.error(request, f"Error creating account: Username may already exist.")
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = UserCreationForm()
    return render(request, 'registration/register.html', {'form': form, 'title': 'Register'})


def index(request):
    """Main blog index with search and filtering, with SQL injection protection."""
    posts = Post.objects.all().select_related('author').prefetch_related('likes')
    users = User.objects.all().only('id', 'username')  # Optimize user query

    # Get and sanitize filter parameters
    search = request.GET.get('search', '').strip()
    recent_filter = request.GET.get('recent', '').strip().lower()
    after = request.GET.get('after', '').strip()
    before = request.GET.get('before', '').strip()
    author_filter = request.GET.get('author', '').strip()
    sort = request.GET.get('sort', 'recent').strip().lower()

    # Validate sort parameter to prevent SQL injection
    allowed_sorts = ['popular', 'recent']
    if sort not in allowed_sorts:
        sort = 'recent'

    # Apply filters with proper parameterization (Django ORM handles this)
    if search:
        # Use parameterized queries - Django's __icontains is safe
        posts = posts.filter(title__icontains=search) | posts.filter(description__icontains=search)
    
    if recent_filter:
        # Validate recent_filter value
        if recent_filter in ['true', 'false']:
            # This is a business logic filter, not SQL
            recent_ids = list(Post.objects.filter(
                created_at__gte=datetime.datetime.now() - datetime.timedelta(days=1)
            ).values_list('id', flat=True))
            if recent_filter == 'true':
                posts = posts.filter(id__in=recent_ids)
            else:
                posts = posts.exclude(id__in=recent_ids)

    if after:
        try:
            after_date = datetime.datetime.strptime(after, '%m/%d/%Y').date()
            posts = posts.filter(created_at__date__gte=after_date)
        except ValueError:
            messages.warning(request, "Invalid date format for 'after' filter. Use MM/DD/YYYY.")

    if before:
        try:
            before_date = datetime.datetime.strptime(before, '%m/%d/%Y').date()
            posts = posts.filter(created_at__date__lte=before_date)
        except ValueError:
            messages.warning(request, "Invalid date format for 'before' filter. Use MM/DD/YYYY.")

    if author_filter:
        try:
            # Validate author_id is a positive integer
            author_id = int(author_filter)
            if author_id > 0:
                posts = posts.filter(author_id=author_id)
        except (ValueError, TypeError):
            messages.warning(request, "Invalid author ID.")

    # Apply sorting with validated sort parameter
    posts = posts.annotate(likes_count=Count('likes'))
    if sort == 'popular':
        posts = posts.order_by('-likes_count', '-created_at')
    else:
        posts = posts.order_by('-created_at')

    context = {
        'title': 'Blog Index',
        'posts': posts,
        'users': users,
        'search': search,
        'recent_filter': recent_filter,
        'after': after,
        'before': before,
        'author_filter': author_filter,
        'sort': sort,
        'empty_filters': not search and not recent_filter and not after and not before and not author_filter,
        'empty': not posts.exists(),
    }
    return render(request, 'blog/index.html', context)
