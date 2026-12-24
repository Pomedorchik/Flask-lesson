import sqlite3

from flask import (
    Blueprint, flash, g, redirect, render_template, request, url_for
)
from werkzeug.exceptions import abort

from flaskr.auth import login_required
from flaskr.db import get_db

bp = Blueprint('blog', __name__)


def get_tags():
    return get_db().execute(
        'SELECT id, title FROM tags ORDER BY title'
    ).fetchall()


def get_post_tag_ids(post_id):
    rows = get_db().execute(
        'SELECT id_tag FROM post_tags WHERE id_post = ?',
        (post_id,)
    ).fetchall()
    return [str(row['id_tag']) for row in rows]


def save_post_tags(db, post_id, tag_ids):
    db.execute('DELETE FROM post_tags WHERE id_post = ?', (post_id,))

    if not tag_ids:
        return

    placeholders = ','.join('?' for _ in tag_ids)
    valid_tags = db.execute(
        f'SELECT id FROM tags WHERE id IN ({placeholders})',
        tag_ids
    ).fetchall()

    for tag in valid_tags:
        db.execute(
            'INSERT INTO post_tags (id_post, id_tag) VALUES (?, ?)',
            (post_id, tag['id'])
        )


@bp.route('/')
def index():
    db = get_db()
    posts = db.execute(
        'SELECT p.id, title, body, created, author_id, username'
        ' FROM post p JOIN user u ON p.author_id = u.id'
        ' ORDER BY created DESC'
    ).fetchall()

    tag_rows = db.execute(
        'SELECT pt.id_post, t.title'
        ' FROM post_tags pt JOIN tags t ON pt.id_tag = t.id'
        ' ORDER BY t.title'
    ).fetchall()

    tags_by_post = {}
    for row in tag_rows:
        tags_by_post.setdefault(row['id_post'], []).append(row['title'])

    posts_with_tags = []
    for post in posts:
        post_data = dict(post)
        post_data['tags'] = tags_by_post.get(post['id'], [])
        posts_with_tags.append(post_data)

    return render_template('blog/index.html', posts=posts_with_tags)


@bp.route('/create', methods=('GET', 'POST'))
@login_required
def create():
    tags = get_tags()

    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        body = request.form.get('body', '')
        selected_tags = request.form.getlist('tags')

        if not title:
            flash('Заголовок обязателен.', 'error')
        else:
            db = get_db()
            try:
                cursor = db.execute(
                    'INSERT INTO post (title, body, author_id)'
                    ' VALUES (?, ?, ?)',
                    (title, body, g.user['id'])
                )
                save_post_tags(db, cursor.lastrowid, selected_tags)
                db.commit()
            except sqlite3.Error:
                db.rollback()
                flash('Не удалось сохранить пост.', 'error')
                return render_template(
                    'blog/create.html', tags=tags, selected_tags=selected_tags
                )
            return redirect(url_for('blog.index'))

        return render_template(
            'blog/create.html', tags=tags, selected_tags=selected_tags
        )

    return render_template('blog/create.html', tags=tags, selected_tags=[])


def get_post(id, check_author=True):
    post = get_db().execute(
        'SELECT p.id, title, body, created, author_id, username'
        ' FROM post p JOIN user u ON p.author_id = u.id'
        ' WHERE p.id = ?',
        (id,)
    ).fetchone()

    if post is None:
        abort(404, f"Post id {id} doesn't exist.")

    if check_author and post['author_id'] != g.user['id']:
        abort(403)

    return post


@bp.route('/<int:id>/update', methods=('GET', 'POST'))
@login_required
def update(id):
    post = get_post(id)
    tags = get_tags()

    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        body = request.form.get('body', '')
        selected_tags = request.form.getlist('tags')

        if not title:
            flash('Заголовок обязателен.', 'error')
        else:
            db = get_db()
            try:
                db.execute(
                    'UPDATE post SET title = ?, body = ? WHERE id = ?',
                    (title, body, id)
                )
                save_post_tags(db, id, selected_tags)
                db.commit()
            except sqlite3.Error:
                db.rollback()
                flash('Не удалось обновить пост.', 'error')
                return render_template(
                    'blog/update.html', post=post, tags=tags,
                    selected_tags=selected_tags
                )
            return redirect(url_for('blog.index'))
    else:
        selected_tags = get_post_tag_ids(id)

    return render_template(
        'blog/update.html', post=post, tags=tags, selected_tags=selected_tags
    )


@bp.route('/<int:id>/delete', methods=('POST',))
@login_required
def delete(id):
    get_post(id)
    db = get_db()
    db.execute('DELETE FROM post_tags WHERE id_post = ?', (id,))
    db.execute('DELETE FROM post WHERE id = ?', (id,))
    db.commit()
    return redirect(url_for('blog.index'))
