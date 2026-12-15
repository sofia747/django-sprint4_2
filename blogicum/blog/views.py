
from django.shortcuts import render, get_object_or_404, redirect
from django.utils import timezone
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.core.paginator import Paginator
from django.urls import reverse_lazy
from django.views.generic import CreateView
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from .forms import UserEditForm, PostForm, CommentForm
from .models import Post, Category, Comment


User = get_user_model()


def filter_published(queryset):
    now = timezone.now()
    return queryset.filter(
        is_published=True,
        is_draft=False,
        category__is_published=True,
        pub_date__lte=now
    )


def index(request):
    posts = filter_published(
        Post.objects.select_related(
            'category', 'location', 'author'
        )
    ).annotate(
        comment_count=Count('comments')
    ).order_by('-pub_date')

    paginator = Paginator(posts, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, 'blog/index.html', {
        'post_list': page_obj,
        'page_obj': page_obj,
    })


def post_detail(request, id):
    post = get_object_or_404(
        Post.objects.select_related(
            'category', 'location', 'author',
            'unpublished_by'
        ),
        pk=id
    )

    if request.user != post.author:
        if (
            not post.is_published
            or post.is_draft
            or not post.category
            or not post.category.is_published
            or post.pub_date > timezone.now()
        ):
            from django.http import Http404
            raise Http404

    comments = post.comments.select_related('author').all()
    form = CommentForm()

    return render(request, 'blog/detail.html', {
        'post': post,
        'comments': comments,
        'form': form,
    })


def category_posts(request, category_slug):
    category = get_object_or_404(
        Category,
        slug=category_slug,
        is_published=True
    )

    posts = filter_published(
        category.posts.select_related('location', 'author')
    )

    paginator = Paginator(posts, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, 'blog/category.html', {
        'category': category,
        'post_list': page_obj,
        'page_obj': page_obj,
    })


def profile(request, username):
    profile = get_object_or_404(
        User,
        username=username
    )

    posts = Post.objects.filter(
        author=profile
    ).select_related(
        'category',
        'location',
        'author',
        'unpublished_by',
    ).annotate(
        comment_count=Count('comments')
    ).order_by('-pub_date')

    if request.user != profile:
        posts = filter_published(posts)

    paginator = Paginator(posts, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, 'blog/profile.html', {
        'profile': profile,
        'page_obj': page_obj,
        'post_list': page_obj,
        'user': request.user,
    })


class RegistrationView(CreateView):
    form_class = UserCreationForm
    template_name = 'registration/registration_form.html'
    success_url = reverse_lazy('login')

    def form_valid(self, form):
        username = form.cleaned_data['username']

        if User.objects.filter(username__iexact=username).exists():
            form.add_error(
                'username',
                'Пользователь с таким именем уже существует.'
            )
            return self.form_invalid(form)

        return super().form_valid(form)


@login_required
def edit_profile(request):
    form = UserEditForm(
        request.POST or None,
        instance=request.user
    )

    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect(
            'blog:profile',
            username=request.user.username
        )

    return render(request, 'blog/user.html', {
        'form': form,
    })


@login_required
def create_post(request):
    form = PostForm(
        request.POST or None,
        request.FILES or None
    )

    if request.method == 'POST' and form.is_valid():
        post = form.save(commit=False)
        post.author = request.user

        if request.POST.get('action') == 'draft':
            post.is_draft = True
            post.is_published = False
        else:
            post.is_draft = False
            post.is_published = True

        post.unpublished_by = None
        post.save()

        return redirect(
            'blog:profile',
            username=request.user.username
        )

    return render(request, 'blog/create.html', {
        'form': form,
    })


@login_required
def edit_post(request, post_id):
    post = get_object_or_404(
        Post.objects.select_related('unpublished_by'),
        pk=post_id
    )

    if post.author != request.user:
        return redirect(
            'blog:post_detail',
            id=post.id
        )

    form = PostForm(
        request.POST or None,
        request.FILES or None,
        instance=post
    )

    if request.method == 'POST' and form.is_valid():
        action = request.POST.get('action')
        was_unpublished_by_admin = (
            post.unpublished_by is not None
            and post.unpublished_by.is_staff
            and not request.user.is_staff
        )

        post = form.save(commit=False)

        if action == 'draft' and not was_unpublished_by_admin:
            post.is_draft = True
            post.is_published = False
            post.unpublished_by = None

        elif action == 'publish' and not was_unpublished_by_admin:
            post.is_draft = False
            post.is_published = True
            post.unpublished_by = None

        post.save()

        return redirect(
            'blog:post_detail',
            id=post.id
        )

    return render(request, 'blog/create.html', {
        'form': form,
        'is_edit': True,
    })


@login_required
def delete_post(request, post_id):
    post = get_object_or_404(
        Post,
        pk=post_id
    )

    if post.author != request.user:
        return redirect(
            'blog:post_detail',
            id=post.id
        )

    if request.method == 'POST':
        post.delete()

        return redirect(
            'blog:profile',
            username=request.user.username
        )

    return render(request, 'blog/delete.html', {
        'post': post,
    })


@login_required
def add_comment(request, post_id):
    post = get_object_or_404(
        Post,
        pk=post_id
    )

    form = CommentForm(request.POST or None)

    if request.method == 'POST' and form.is_valid():
        comment = form.save(commit=False)
        comment.post = post
        comment.author = request.user
        comment.save()

        return redirect(
            'blog:post_detail',
            id=post.id
        )

    return render(request, 'blog/detail.html', {
        'post': post,
        'comments': post.comments.select_related('author').all(),
        'form': form,
    })


@login_required
def edit_comment(request, post_id, comment_id):
    comment = get_object_or_404(
        Comment,
        pk=comment_id,
        post_id=post_id
    )

    if comment.author != request.user:
        return redirect(
            'blog:post_detail',
            id=post_id
        )

    form = CommentForm(
        request.POST or None,
        instance=comment
    )

    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect(
            'blog:post_detail',
            id=post_id
        )

    return render(request, 'blog/comment.html', {
        'form': form,
        'post': comment.post,
        'comment': comment,
    })


@login_required
def delete_comment(request, post_id, comment_id):
    comment = get_object_or_404(
        Comment,
        pk=comment_id,
        post_id=post_id
    )

    if comment.author != request.user:
        return redirect(
            'blog:post_detail',
            id=post_id
        )

    if request.method == 'POST':
        comment.delete()

        return redirect(
            'blog:post_detail',
            id=post_id
        )

    return render(request, 'blog/comment.html', {
        'comment': comment,
        'post': comment.post,
    })


@login_required
def unpublish_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)

    if request.method != 'POST':
        return redirect(
            'blog:profile',
            username=request.user.username
        )

    if post.author != request.user:
        return redirect(
            'blog:post_detail',
            id=post.id
        )

    if post.is_draft or not post.is_published:
        return redirect(
            'blog:profile',
            username=request.user.username
        )

    post.is_published = False
    post.unpublished_by = request.user
    post.save(
        update_fields=['is_published', 'unpublished_by']
    )

    return redirect(
        'blog:profile',
        username=request.user.username
    )


@login_required
def publish_post(request, post_id):
    post = get_object_or_404(
        Post.objects.select_related('unpublished_by'),
        pk=post_id
    )

    if request.method != 'POST':
        return redirect(
            'blog:profile',
            username=request.user.username
        )

    is_author = post.author == request.user
    is_admin = request.user.is_staff

    if not is_author and not is_admin:
        return redirect(
            'blog:post_detail',
            id=post.id
        )

    if (
        post.unpublished_by is not None
        and post.unpublished_by.is_staff
        and not is_admin
    ):
        return redirect(
            'blog:profile',
            username=request.user.username
        )

    post.is_published = True
    post.is_draft = False
    post.unpublished_by = None
    post.save(
        update_fields=[
            'is_published',
            'is_draft',
            'unpublished_by'
        ]
    )

    return redirect(
        'blog:profile',
        username=post.author.username
    )
