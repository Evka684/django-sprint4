from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.timezone import now
from django.views.decorators.http import require_POST

from core.constants import POSTS_BY_PAGE
from .forms import CommentForm, PostForm, ProfileForm
from .models import Category, Post


def public_posts():
    return Q(
        is_published=True, pub_date__lte=now(), category__is_published=True,
    )


def filtered_select_posts(posts):
    return posts.filter(public_posts())


def post_page(request, posts):
    posts = posts.select_related('author', 'category', 'location').annotate(
        comment_count=Count('comments')
    ).order_by('-pub_date', '-pk')
    return Paginator(posts, POSTS_BY_PAGE).get_page(request.GET.get('page'))


def visible_post(request, post_id):
    visibility = public_posts()
    if request.user.is_authenticated:
        visibility |= Q(author=request.user)
    return get_object_or_404(
        Post.objects.select_related('author', 'category', 'location'),
        visibility, pk=post_id,
    )


def index(request):
    return render(request, 'blog/index.html', {
        'page_obj': post_page(request, filtered_select_posts(Post.objects)),
    })


def category_posts(request, category_slug):
    category = get_object_or_404(
        Category, slug=category_slug, is_published=True,
    )
    return render(request, 'blog/category.html', {
        'page_obj': post_page(request, filtered_select_posts(category.posts)),
        'category': category,
    })


def profile(request, username):
    profile_user = get_object_or_404(get_user_model(), username=username)
    posts = profile_user.posts.all()
    if request.user != profile_user:
        posts = filtered_select_posts(posts)
    return render(request, 'blog/profile.html', {
        'profile': profile_user,
        'page_obj': post_page(request, posts),
    })


@login_required
def edit_profile(request):
    form = ProfileForm(
        request.POST if request.method == 'POST' else None,
        instance=request.user,
    )
    if form.is_valid():
        user = form.save()
        return redirect('blog:profile', username=user.username)
    return render(request, 'blog/user.html', {'form': form})


def render_post_detail(request, post, form):
    return render(request, 'blog/detail.html', {
        'post': post,
        'form': form,
        'comments': post.comments.select_related('author'),
    })


def post_detail(request, post_id):
    post = visible_post(request, post_id)
    return render_post_detail(request, post, CommentForm())


def post_form(request, instance=None):
    if request.method == 'POST':
        return PostForm(request.POST, request.FILES, instance=instance)
    return PostForm(instance=instance)


@login_required
def create_post(request):
    form = post_form(request)
    if form.is_valid():
        post = form.save(commit=False)
        post.author = request.user
        post.save()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def edit_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if request.user != post.author:
        return redirect('blog:post_detail', post_id=post_id)
    form = post_form(request, post)
    if form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def delete_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id, author=request.user)
    if request.method == 'POST':
        post.delete()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/create.html', {
        'form': PostForm(instance=post),
    })


@login_required
@require_POST
def add_comment(request, post_id):
    post = visible_post(request, post_id)
    form = CommentForm(request.POST)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.post = post
        comment.author = request.user
        comment.save()
        return redirect('blog:post_detail', post_id=post_id)
    return render_post_detail(request, post, form)


def owned_comment(request, post_id, comment_id):
    post = visible_post(request, post_id)
    return get_object_or_404(post.comments, pk=comment_id, author=request.user)


@login_required
def edit_comment(request, post_id, comment_id):
    comment = owned_comment(request, post_id, comment_id)
    form = CommentForm(
        request.POST if request.method == 'POST' else None, instance=comment,
    )
    if form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/comment.html', {
        'form': form, 'comment': comment,
    })


@login_required
def delete_comment(request, post_id, comment_id):
    comment = owned_comment(request, post_id, comment_id)
    if request.method == 'POST':
        comment.delete()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/comment.html', {'comment': comment})
