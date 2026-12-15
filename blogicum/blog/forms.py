
from django import forms
from django.contrib.auth import get_user_model
from django.utils import timezone

from .models import Post, Comment


User = get_user_model()


class UserEditForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'username', 'email')


class PostForm(forms.ModelForm):
    class Meta:
        model = Post
        fields = (
            'title',
            'text',
            'image',
            'pub_date',
            'location',
            'category',
        )
        widgets = {
            'pub_date': forms.DateTimeInput(
                format='%d.%m.%Y %H:%M',
                attrs={
                    'type': 'text',
                    'placeholder': '10.12.2026 15:30',
                    'autocomplete': 'off',
                },
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['pub_date'].input_formats = ['%d.%m.%Y %H:%M']

        if not self.instance.pk and not self.is_bound:
            self.fields['pub_date'].initial = timezone.localtime()

    def clean_pub_date(self):
        pub_date = self.cleaned_data['pub_date']

        current_time = timezone.localtime().replace(
            second=0,
            microsecond=0,
        )

        if pub_date < current_time:
            if not self.instance.pk or pub_date != self.instance.pub_date:
                raise forms.ValidationError(
                    'Нельзя установить дату публикации в прошлом.'
                )

        return pub_date


class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ('text',)
        widgets = {
            'text': forms.Textarea(
                attrs={
                    'rows': 3,
                    'placeholder': 'Напишите комментарий...',
                }
            )
        }
