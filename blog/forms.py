import re
from django import forms
from django.core.exceptions import ValidationError
from .models import Post, Comment


class HtmlSanitizer:
    """Custom sanitizer to remove potentially dangerous HTML tags."""
    
    @staticmethod
    def sanitize(text):
        """Remove script tags and other potentially dangerous HTML."""
        if not text:
            return text
        # Remove script tags and their content
        text = re.sub(r'<script\b[^<]*(?:(?!<\/script>)<[^<]*)*<\/script>', '', text, flags=re.IGNORECASE)
        # Remove other potentially dangerous tags
        dangerous_tags = ['iframe', 'object', 'embed', 'form', 'input', 'button']
        for tag in dangerous_tags:
            pattern = rf'<{tag}\b[^<]*(?:(?!</{tag}>)[^<]*)*</{tag}>'
            text = re.sub(pattern, '', text, flags=re.IGNORECASE)
        return text


class PostForm(forms.ModelForm):
    """Form for creating and editing posts with enhanced validation."""
    
    class Meta:
        model = Post
        fields = ['title', 'description']
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'form-control', 
                'placeholder': 'Title',
                'maxlength': 200,
                'autocomplete': 'off'
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-control', 
                'placeholder': 'Description', 
                'rows': 4,
                'maxlength': 2000
            }),
        }
    
    def clean_title(self):
        """Clean and validate the title field."""
        title = self.cleaned_data.get('title', '').strip()
        
        if not title:
            raise ValidationError('Title cannot be empty.')
        
        if len(title) > 200:
            raise ValidationError('Title must be 200 characters or less.')
        
        # Check for SQL injection patterns
        sql_patterns = [
            r"(\b(SELECT|INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|EXEC|EXECUTE)\b)",
            r";",
            r"--",
            r"/\*.*?\*/",
        ]
        
        for pattern in sql_patterns:
            if re.search(pattern, title, re.IGNORECASE):
                raise ValidationError('Title contains invalid characters or patterns.')
        
        # Sanitize HTML
        title = HtmlSanitizer.sanitize(title)
        
        return title
    
    def clean_description(self):
        """Clean and validate the description field."""
        description = self.cleaned_data.get('description', '').strip()
        
        if not description:
            raise ValidationError('Description cannot be empty.')
        
        if len(description) > 2000:
            raise ValidationError('Description must be 2000 characters or less.')
        
        # Check for SQL injection patterns
        sql_patterns = [
            r"(\b(SELECT|INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|EXEC|EXECUTE)\b)",
            r";",
            r"--",
            r"/\*.*?\*/",
        ]
        
        for pattern in sql_patterns:
            if re.search(pattern, description, re.IGNORECASE):
                raise ValidationError('Description contains invalid characters or patterns.')
        
        # Sanitize HTML
        description = HtmlSanitizer.sanitize(description)
        
        return description


class CommentForm(forms.ModelForm):
    """Form for creating comments with enhanced validation."""
    
    class Meta:
        model = Comment
        fields = ['description']
        widgets = {
            'description': forms.Textarea(attrs={
                'class': 'form-control', 
                'placeholder': 'Add a comment...', 
                'rows': 2,
                'maxlength': 5000
            }),
        }
    
    def clean_description(self):
        """Clean and validate the description field."""
        description = self.cleaned_data.get('description', '').strip()
        
        if not description:
            raise ValidationError('Comment cannot be empty.')
        
        if len(description) > 5000:
            raise ValidationError('Comment must be 5000 characters or less.')
        
        # Check for SQL injection patterns
        sql_patterns = [
            r"(\b(SELECT|INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|EXEC|EXECUTE)\b)",
            r";",
            r"--",
            r"/\*.*?\*/",
        ]
        
        for pattern in sql_patterns:
            if re.search(pattern, description, re.IGNORECASE):
                raise ValidationError('Comment contains invalid characters or patterns.')
        
        # Sanitize HTML
        description = HtmlSanitizer.sanitize(description)
        
        return description
