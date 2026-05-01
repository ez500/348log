import datetime
import re

from django.db import models
from django.db import transaction
from django.utils import timezone
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError


def validate_title(value):
    """Validate post title to prevent SQL injection and ensure proper format."""
    if not value.strip():
        raise ValidationError('Title cannot be empty or whitespace only.')
    # Remove potentially dangerous SQL characters
    if re.search(r';', value):
        raise ValidationError('Title contains invalid characters.')
    # Limit length after stripping
    if len(value.strip()) > 200:
        raise ValidationError('Title is too long.')


def validate_description(value):
    """Validate post/comment description to prevent SQL injection and XSS."""
    if not value.strip():
        raise ValidationError('Description cannot be empty or whitespace only.')
    # Remove potentially dangerous SQL characters
    if re.search(r';', value):
        raise ValidationError('Description contains invalid characters.')
    # Basic XSS prevention (Django templates handle most XSS, but extra layer helps)
    if re.search(r'<script.*?>', value, re.IGNORECASE):
        raise ValidationError('Description contains invalid HTML tags.')


class Post(models.Model):
    title = models.CharField(
        max_length=200,
        validators=[validate_title],
        help_text="Enter a title for your post (max 200 characters)"
    )
    description = models.CharField(
        max_length=2000,
        validators=[validate_description],
        help_text="Enter the content of your post (max 2000 characters)"
    )
    author = models.ForeignKey(
        User, 
        on_delete=models.CASCADE, 
        null=True, 
        blank=True,
        related_name='authored_posts'
    )
    likes = models.ManyToManyField(
        User, 
        related_name='post_likes', 
        blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['-created_at'], name='post_created_at_idx'),
            models.Index(fields=['author', '-created_at'], name='post_author_cr_idx'),
            models.Index(fields=['title'], name='post_title_idx'),
        ]

    def clean(self):
        """Clean and validate model data before saving."""
        super().clean()
        if self.title:
            self.title = self.title.strip()
        if self.description:
            self.description = self.description.strip()

    def save(self, *args, **kwargs):
        """Override save to ensure data cleaning and validation."""
        self.full_clean()
        super().save(*args, **kwargs)

    def was_published_recently(self):
        return self.created_at >= timezone.now() - datetime.timedelta(days=1)

    def get_likes_count(self):
        """Get the count of likes for this post."""
        return self.likes.count()

    def toggle_like(self, user):
        """
        Atomically toggle a like for a user to prevent race conditions.
        Returns True if liked, False if unliked.
        """
        with transaction.atomic():
            # Use select_for_update to lock the post during this operation
            post = Post.objects.select_for_update().get(pk=self.pk)
            if user in post.likes.all():
                post.likes.remove(user)
                return False
            else:
                post.likes.add(user)
                return True

    def __str__(self):
        return f"{self.title}: {self.description[:50]}..." if len(self.description) > 50 else f"{self.title}: {self.description}"


class Comment(models.Model):
    post = models.ForeignKey(
        Post, 
        related_name='comments', 
        on_delete=models.CASCADE
    )
    author = models.ForeignKey(
        User, 
        on_delete=models.CASCADE,
        related_name='authored_comments'
    )
    description = models.TextField(
        validators=[validate_description],
        help_text="Enter your comment"
    )
    likes = models.ManyToManyField(
        User, 
        related_name='comment_likes', 
        blank=True
    )
    is_pinned = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-is_pinned', '-created_at']
        indexes = [
            models.Index(fields=['post', '-is_pinned', '-created_at'], name='comment_post_pin_cr_idx'),
            models.Index(fields=['author', '-created_at'], name='comment_auth_cr_idx'),
            models.Index(fields=['is_pinned'], name='comment_pinned_idx'),
            models.Index(fields=['-created_at'], name='comment_cr_idx'),
        ]

    def clean(self):
        """Clean and validate model data before saving."""
        super().clean()
        if self.description:
            self.description = self.description.strip()

    def save(self, *args, **kwargs):
        """Override save to ensure data cleaning and validation."""
        self.full_clean()
        super().save(*args, **kwargs)

    def get_likes_count(self):
        """Get the count of likes for this comment."""
        return self.likes.count()

    def toggle_like(self, user):
        """
        Atomically toggle a like for a user to prevent race conditions.
        Returns True if liked, False if unliked.
        """
        with transaction.atomic():
            # Use select_for_update to lock the comment during this operation
            comment = Comment.objects.select_for_update().get(pk=self.pk)
            if user in comment.likes.all():
                comment.likes.remove(user)
                return False
            else:
                comment.likes.add(user)
                return True

    def toggle_pin(self):
        """
        Atomically toggle pin status for this comment.
        Should only be called by the post author.
        """
        with transaction.atomic():
            comment = Comment.objects.select_for_update().get(pk=self.pk)
            comment.is_pinned = not comment.is_pinned
            comment.save(update_fields=['is_pinned', 'updated_at'])
            return comment.is_pinned

    def __str__(self):
        return f"Comment by {self.author} on {self.post.title}"
