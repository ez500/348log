### CS 348 Project - Blog

The course is mainly about theory of data management. In this repository, a blog is made using the Django Python web
framework.

### Database Schema (Relational Tables)

**User (Built-in `auth_user`)**
* `id` (Primary Key, Integer)
* `password` (String)
* `last_login` (DateTime)
* `is_superuser` (Boolean)
* `username` (String)
* `first_name` (String)
* `last_name` (String)
* `email` (String)
* `is_staff` (Boolean)
* `is_active` (Boolean)
* `date_joined` (DateTime)

**Post (`blog_post`)**
* `id` (Primary Key, Integer)
* `title` (String)
* `description` (String)
* `created_at` (DateTime)
* `updated_at` (DateTime)
* `author_id` (Foreign Key -> `User.id`)

**Post Likes (`blog_post_likes` - Many-to-Many Linking Table)**
* `id` (Primary Key, Integer)
* `post_id` (Foreign Key -> `Post.id`)
* `user_id` (Foreign Key -> `User.id`)

**Comment (`blog_comment`)**
* `id` (Primary Key, Integer)
* `description` (Text)
* `is_pinned` (Boolean)
* `created_at` (DateTime)
* `updated_at` (DateTime)
* `post_id` (Foreign Key -> `Post.id`)
* `author_id` (Foreign Key -> `User.id`)

**Comment Likes (`blog_comment_likes` - Many-to-Many Linking Table)**
* `id` (Primary Key, Integer)
* `comment_id` (Foreign Key -> `Comment.id`)
* `user_id` (Foreign Key -> `User.id`)
