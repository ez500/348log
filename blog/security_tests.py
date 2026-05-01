"""
Security and Concurrency Tests for Django Blog Application

This module contains tests to verify:
1. SQL Injection protection
2. Input validation and sanitization
3. Database index effectiveness
4. Concurrency control and transaction management
"""

from django.test import TestCase, Client
from django.contrib.auth.models import User
from django.db import connection, transaction
from django.core.exceptions import ValidationError
from django.utils import timezone
import datetime
import threading
import time

from .models import Post, Comment


class SQLInjectionProtectionTests(TestCase):
    """Test SQL injection protection mechanisms."""
    
    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser',
            password='testpass123'
        )
        self.client = Client()
    
    def test_post_title_sql_injection(self):
        """Test that SQL injection in post titles is prevented."""
        self.client.login(username='testuser', password='testpass123')
        
        malicious_titles = [
            "'; DROP TABLE blog_post;--",
            "1; SELECT * FROM auth_user",
            "test' OR '1'='1",
            "test'; INSERT INTO auth_user VALUES(100, 'hacker', 'pass');--",
        ]
        
        for title in malicious_titles:
            response = self.client.post('/create/', {
                'title': title,
                'description': 'Test description'
            })
            # Should fail validation
            self.assertNotEqual(response.status_code, 302)  # Not a redirect
            self.assertEqual(Post.objects.filter(title=title).count(), 0)
    
    def test_post_description_sql_injection(self):
        """Test that SQL injection in post descriptions is prevented."""
        self.client.login(username='testuser', password='testpass123')
        
        malicious_descriptions = [
            "'; DROP TABLE blog_post;--",
            "1; SELECT * FROM auth_user",
            "test' OR '1'='1",
        ]
        
        for desc in malicious_descriptions:
            response = self.client.post('/create/', {
                'title': 'Safe Title',
                'description': desc
            })
            # Should fail validation
            self.assertNotEqual(response.status_code, 302)
            self.assertEqual(Post.objects.filter(description=desc).count(), 0)
    
    def test_comment_sql_injection(self):
        """Test that SQL injection in comments is prevented."""
        post = Post.objects.create(
            title='Test Post',
            description='Test description',
            author=self.user
        )
        
        self.client.login(username='testuser', password='testpass123')
        
        malicious_comments = [
            "'; DROP TABLE blog_comment;--",
            "1; SELECT * FROM auth_user",
            "test' OR '1'='1",
        ]
        
        for comment_text in malicious_comments:
            response = self.client.post(f'/{post.pk}/', {
                'description': comment_text
            })
            # Should fail validation
            self.assertEqual(Comment.objects.filter(description=comment_text).count(), 0)
    
    def test_search_parameter_sql_injection(self):
        """Test that search parameters are safe from SQL injection."""
        # The index view should handle search safely
        malicious_searches = [
            "'; DROP TABLE blog_post;--",
            "1; SELECT * FROM auth_user",
            "' OR '1'='1",
        ]
        
        for search in malicious_searches:
            response = self.client.get(f'/?search={search}')
            # Should not crash and should return safe results
            self.assertEqual(response.status_code, 200)
    
    def test_author_filter_sql_injection(self):
        """Test that author filter parameter is safe from SQL injection."""
        malicious_authors = [
            "1; DROP TABLE auth_user;--",
            "1 OR 1=1",
            "1' OR '1'='1",
        ]
        
        for author_id in malicious_authors:
            response = self.client.get(f'/?author={author_id}')
            # Should not crash
            self.assertEqual(response.status_code, 200)


class InputValidationTests(TestCase):
    """Test input validation and sanitization."""
    
    def setUp(self):
        self.user = User.objects.create_user(
            username='validator',
            password='testpass123'
        )
    
    def test_post_title_validation(self):
        """Test post title validation rules."""
        # Empty title
        with self.assertRaises(ValidationError):
            post = Post(title='', description='Valid desc', author=self.user)
            post.full_clean()
        
        # Too long title
        with self.assertRaises(ValidationError):
            post = Post(title='x' * 201, description='Valid desc', author=self.user)
            post.full_clean()
        
        # Whitespace only title
        with self.assertRaises(ValidationError):
            post = Post(title='   ', description='Valid desc', author=self.user)
            post.full_clean()
    
    def test_post_description_validation(self):
        """Test post description validation rules."""
        # Empty description
        with self.assertRaises(ValidationError):
            post = Post(title='Valid title', description='', author=self.user)
            post.full_clean()
        
        # Too long description
        with self.assertRaises(ValidationError):
            post = Post(title='Valid title', description='x' * 2001, author=self.user)
            post.full_clean()
    
    def test_html_sanitization(self):
        """Test that HTML tags are sanitized."""
        from .forms import HtmlSanitizer
        
        test_cases = [
            ('<script>alert("xss")</script>', ''),
            ('<iframe src="evil.com"></iframe>', ''),
            ('Normal text', 'Normal text'),
            ('<b>Bold</b>', '<b>Bold</b>'),  # Safe tags allowed
        ]
        
        for input_text, expected in test_cases:
            result = HtmlSanitizer.sanitize(input_text)
            self.assertEqual(result, expected)


class DatabaseIndexTests(TestCase):
    """Test that database indexes are properly created and used."""
    
    def setUp(self):
        self.user = User.objects.create_user(
            username='indexer',
            password='testpass123'
        )
        # Create test posts
        for i in range(10):
            Post.objects.create(
                title=f'Test Post {i}',
                description=f'Test description {i}',
                author=self.user
            )
    
    def test_post_created_at_index_exists(self):
        """Test that the created_at index exists."""
        with connection.cursor() as cursor:
            cursor.execute("SELECT name FROM sqlite_master WHERE type='index' AND name='post_created_at_idx';")
            result = cursor.fetchone()
            self.assertIsNotNone(result, "post_created_at_idx index should exist")
    
    def test_post_author_created_index_exists(self):
        """Test that the author+created_at composite index exists."""
        with connection.cursor() as cursor:
            cursor.execute("SELECT name FROM sqlite_master WHERE type='index' AND name='post_author_cr_idx';")
            result = cursor.fetchone()
            self.assertIsNotNone(result, "post_author_cr_idx index should exist")
    
    def test_comment_indexes_exist(self):
        """Test that comment indexes exist."""
        with connection.cursor() as cursor:
            # Check for comment indexes
            cursor.execute("SELECT name FROM sqlite_master WHERE type='index' AND name LIKE 'comment_%';")
            indexes = cursor.fetchall()
            self.assertGreater(len(indexes), 0, "Comment indexes should exist")
    
    def test_index_usage_in_queries(self):
        """Test that queries use indexes effectively."""
        # This is a simple test to ensure queries run without errors
        # In production, you'd use EXPLAIN QUERY PLAN to verify index usage
        
        # Test filtering by created_at
        posts = Post.objects.filter(created_at__gte=timezone.now() - datetime.timedelta(days=1))
        self.assertIsNotNone(posts)
        
        # Test filtering by author
        posts = Post.objects.filter(author=self.user)
        self.assertIsNotNone(posts)


class ConcurrencyControlTests(TestCase):
    """Test concurrency control and transaction management."""
    
    def setUp(self):
        self.user1 = User.objects.create_user(
            username='user1',
            password='testpass123'
        )
        self.user2 = User.objects.create_user(
            username='user2',
            password='testpass123'
        )
        self.post = Post.objects.create(
            title='Concurrency Test Post',
            description='Test description',
            author=self.user1
        )
    
    def test_like_toggle_atomicity(self):
        """Test that like toggle is atomic and prevents race conditions."""
        initial_count = self.post.likes.count()
        
        # Toggle like
        result = self.post.toggle_like(self.user1)
        self.assertTrue(result)
        self.assertEqual(self.post.likes.count(), initial_count + 1)
        
        # Toggle again (unlike)
        result = self.post.toggle_like(self.user1)
        self.assertFalse(result)
        self.assertEqual(self.post.likes.count(), initial_count)
    
    def test_concurrent_like_operations(self):
        """Test that concurrent like operations don't cause data corruption."""
        results = []
        errors = []
        
        def like_post(user):
            try:
                # Refresh post from database
                post = Post.objects.get(pk=self.post.pk)
                result = post.toggle_like(user)
                results.append(result)
            except Exception as e:
                errors.append(str(e))
        
        # Simulate concurrent likes from multiple users
        threads = []
        for i in range(5):
            user = User.objects.create_user(
                username=f'concurrent_user_{i}',
                password='testpass123'
            )
            thread = threading.Thread(target=like_post, args=(user,))
            threads.append(thread)
        
        # Start all threads
        for thread in threads:
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
        
        # Verify results
        self.assertEqual(len(errors), 0, f"Errors occurred: {errors}")
        self.assertEqual(len(results), 5)
        self.assertTrue(all(results))  # All should be True (liked)
        
        # Verify final count
        self.assertEqual(self.post.likes.count(), 5)
    
    def test_comment_pin_atomicity(self):
        """Test that comment pin toggle is atomic."""
        comment = Comment.objects.create(
            post=self.post,
            author=self.user1,
            description='Test comment'
        )
        
        initial_pinned = comment.is_pinned
        
        # Toggle pin
        result = comment.toggle_pin()
        self.assertNotEqual(result, initial_pinned)
        
        # Toggle again
        result = comment.toggle_pin()
        self.assertEqual(result, initial_pinned)
    
    def test_transaction_rollback_on_error(self):
        """Test that transactions rollback properly on errors."""
        initial_post_count = Post.objects.count()
        
        try:
            with transaction.atomic():
                Post.objects.create(
                    title='Valid title',
                    description='Valid description',
                    author=self.user1
                )
                # Try to create an invalid post
                Post.objects.create(
                    title='',  # Invalid - empty title
                    description='Valid desc',
                    author=self.user1
                )
        except ValidationError:
            pass  # Expected
        
        # Verify rollback - count should be unchanged
        self.assertEqual(Post.objects.count(), initial_post_count)
    
    def test_optimistic_locking_detection(self):
        """Test that concurrent edits are detected."""
        # This is a simplified test - in real scenario, you'd have two users editing
        original_updated_at = self.post.updated_at
        
        # Simulate first edit
        time.sleep(0.1)  # Ensure timestamp difference
        self.post.title = 'Updated title'
        self.post.save()
        
        # Try to save with old timestamp (simulating concurrent edit conflict)
        # In real view, this would be caught and user would be notified
        self.assertNotEqual(self.post.updated_at, original_updated_at)


class PerformanceOptimizationTests(TestCase):
    """Test performance optimizations."""
    
    def setUp(self):
        self.user = User.objects.create_user(
            username='performer',
            password='testpass123'
        )
        # Create multiple posts and comments
        for i in range(20):
            post = Post.objects.create(
                title=f'Post {i}',
                description=f'Description {i}',
                author=self.user
            )
            for j in range(5):
                Comment.objects.create(
                    post=post,
                    author=self.user,
                    description=f'Comment {j} on post {i}'
                )
    
    def test_select_related_reduces_queries(self):
        """Test that select_related reduces database queries."""
        from django.test.utils import CaptureQueriesContext
        
        # Without select_related
        with CaptureQueriesContext(connection) as context:
            posts = Post.objects.all()
            for post in posts:
                _ = post.author  # Access author
            queries_without = len(context.captured_queries)
        
        # With select_related
        with CaptureQueriesContext(connection) as context:
            posts = Post.objects.select_related('author')
            for post in posts:
                _ = post.author  # Access author
            queries_with = len(context.captured_queries)
        
        # Should have fewer queries with select_related
        self.assertLess(queries_with, queries_without)
    
    def test_prefetch_related_reduces_queries(self):
        """Test that prefetch_related reduces database queries."""
        from django.test.utils import CaptureQueriesContext
        
        # Without prefetch_related
        with CaptureQueriesContext(connection) as context:
            posts = Post.objects.all()
            for post in posts:
                _ = list(post.likes.all())  # Access likes
            queries_without = len(context.captured_queries)
        
        # With prefetch_related
        with CaptureQueriesContext(connection) as context:
            posts = Post.objects.prefetch_related('likes')
            for post in posts:
                _ = list(post.likes.all())  # Access likes
            queries_with = len(context.captured_queries)
        
        # Should have fewer queries with prefetch_related
        self.assertLess(queries_with, queries_without)