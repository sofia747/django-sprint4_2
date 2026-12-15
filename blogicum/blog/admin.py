
from django.contrib import admin

from .models import Category, Location, Post, Comment


admin.site.empty_value_display = 'Не задано'


@admin.action(description='Снять выбранные публикации с публикации')
def unpublish_posts(modeladmin, request, queryset):
    queryset.filter(
        is_published=True,
        is_draft=False
    ).update(
        is_published=False,
        unpublished_by=request.user
    )


@admin.action(description='Опубликовать выбранные записи')
def publish_posts(modeladmin, request, queryset):
    queryset.filter(
        is_published=False,
        is_draft=False
    ).update(
        is_published=True,
        unpublished_by=None
    )


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = (
        'title',
        'author',
        'category',
        'pub_date',
        'is_published',
        'unpublished_by',
        'created_at',
    )

    list_display_links = ('title',)
    list_editable = ('is_published',)

    list_filter = (
        'is_published',
        'is_draft',
        'category',
        'pub_date',
    )

    search_fields = (
        'title',
        'text',
        'author__username',
    )

    list_per_page = 10
    date_hierarchy = 'pub_date'

    list_select_related = (
        'author',
        'category',
        'unpublished_by',
    )

    ordering = ('-pub_date',)

    actions = (
        unpublish_posts,
        publish_posts,
    )

    def save_model(self, request, obj, form, change):
        if change:
            old_post = Post.objects.get(pk=obj.pk)

            if old_post.is_published and not obj.is_published:
                obj.unpublished_by = request.user

            elif not old_post.is_published and obj.is_published:
                obj.unpublished_by = None

        super().save_model(request, obj, form, change)

    def get_changelist_formset(self, request, **kwargs):
        FormSet = super().get_changelist_formset(
            request,
            **kwargs
        )

        class AuditedFormSet(FormSet):
            def save_existing(self, form, obj, commit=True):
                old_post = Post.objects.get(pk=obj.pk)
                instance = form.save(commit=False)

                if old_post.is_published and not instance.is_published:
                    instance.unpublished_by = request.user

                elif not old_post.is_published and instance.is_published:
                    instance.unpublished_by = None

                if commit:
                    instance.save()
                    form.save_m2m()

                return instance

        return AuditedFormSet


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = (
        'title',
        'slug',
        'is_published',
        'created_at',
    )
    list_filter = ('is_published',)
    search_fields = ('title', 'slug')
    list_per_page = 10


@admin.register(Location)
class LocationAdmin(admin.ModelAdmin):
    list_display = (
        'name',
        'is_published',
        'created_at',
    )
    list_filter = ('is_published',)
    search_fields = ('name',)
    list_per_page = 10


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = (
        'text',
        'post',
        'author',
        'created_at',
    )
    list_filter = ('created_at',)
    search_fields = (
        'text',
        'author__username',
        'post__title',
    )
    list_per_page = 10
    date_hierarchy = 'created_at'
    list_select_related = ('post', 'author')
    ordering = ('-created_at',)
