from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import CommentForm, PostForm, ProfileForm
from .models import Category, Post

User = get_user_model()
POSTS_PER_PAGE = 10


def visible_posts():
    return Q(
        is_published=True,
        pub_date__lte=timezone.now(),
        category__is_published=True,
    )


def post_list():
    return Post.objects.select_related(
        'author', 'category', 'location',
    ).annotate(comment_count=Count('comments')).order_by('-pub_date', '-pk')


def page_for(request, posts):
    return Paginator(posts, POSTS_PER_PAGE).get_page(request.GET.get('page'))


def index(request):
    posts = post_list().filter(visible_posts())
    return render(
        request, 'blog/index.html', {'page_obj': page_for(request, posts)},
    )


def category_posts(request, category_slug):
    category = get_object_or_404(
        Category, slug=category_slug, is_published=True,
    )
    posts = post_list().filter(visible_posts(), category=category)
    return render(request, 'blog/category.html', {
        'category': category,
        'page_obj': page_for(request, posts),
    })


def profile(request, username):
    owner = get_object_or_404(User, username=username)
    posts = post_list().filter(author=owner)
    if request.user != owner:
        posts = posts.filter(visible_posts())
    return render(request, 'blog/profile.html', {
        'profile': owner,
        'page_obj': page_for(request, posts),
    })


def post_for_user(request, post_id):
    posts = Post.objects.select_related('author', 'category', 'location')
    allowed = visible_posts()
    if request.user.is_authenticated:
        allowed |= Q(author=request.user)
    return get_object_or_404(posts.filter(allowed), pk=post_id)


def post_detail(request, post_id):
    post = post_for_user(request, post_id)
    return render(request, 'blog/detail.html', {
        'post': post,
        'form': CommentForm(),
        'comments': post.comments.select_related('author'),
    })


@login_required
def edit_profile(request):
    data = request.POST if request.method == 'POST' else None
    form = ProfileForm(data, instance=request.user)
    if form.is_valid():
        form.save()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/user.html', {'form': form})


@login_required
def create_post(request):
    data = request.POST if request.method == 'POST' else None
    form = PostForm(data, request.FILES or None)
    if form.is_valid():
        post = form.save(commit=False)
        post.author = request.user
        post.save()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def edit_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if post.author != request.user:
        return redirect('blog:post_detail', post_id=post_id)
    data = request.POST if request.method == 'POST' else None
    form = PostForm(data, request.FILES or None, instance=post)
    if form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def delete_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if post.author != request.user:
        return redirect('blog:post_detail', post_id=post_id)
    if request.method == 'POST':
        post.delete()
        return redirect('blog:profile', username=request.user.username)
    return render(
        request, 'blog/create.html', {'form': PostForm(instance=post)},
    )


@login_required
def add_comment(request, post_id):
    post = post_for_user(request, post_id)
    if request.method == 'POST':
        form = CommentForm(request.POST)
        if form.is_valid():
            comment = form.save(commit=False)
            comment.post = post
            comment.author = request.user
            comment.save()
        else:
            return render(request, 'blog/detail.html', {
                'post': post,
                'form': form,
                'comments': post.comments.select_related('author'),
            })
    return redirect('blog:post_detail', post_id=post_id)


@login_required
def edit_comment(request, post_id, comment_id):
    post = post_for_user(request, post_id)
    comment = get_object_or_404(post.comments, pk=comment_id)
    if comment.author != request.user:
        return redirect('blog:post_detail', post_id=post_id)
    data = request.POST if request.method == 'POST' else None
    form = CommentForm(data, instance=comment)
    if form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id=post_id)
    return render(
        request, 'blog/comment.html', {'form': form, 'comment': comment},
    )


@login_required
def delete_comment(request, post_id, comment_id):
    post = post_for_user(request, post_id)
    comment = get_object_or_404(post.comments, pk=comment_id)
    if comment.author != request.user:
        return redirect('blog:post_detail', post_id=post_id)
    if request.method == 'POST':
        comment.delete()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/comment.html', {'comment': comment})
