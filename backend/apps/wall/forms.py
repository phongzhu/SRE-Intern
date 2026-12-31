from django import forms

from .models import Comment, Post, PostReport


class MessageField(forms.CharField):
    """Counts a line break as one character, as the browser does."""

    widget = forms.Textarea

    def to_python(self, value):
        return super().to_python(value).replace('\r\n', '\n')


class PostForm(forms.ModelForm):
    message = MessageField(max_length=3000)

    class Meta:
        model = Post
        fields = ('category', 'title', 'message', 'anonymous')


class CommentForm(forms.ModelForm):
    message = MessageField(max_length=1600)

    class Meta:
        model = Comment
        fields = ('message', 'parent')

    def __init__(self, *args, post, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['parent'].queryset = post.comments.all()


class ReportForm(forms.ModelForm):
    class Meta:
        model = PostReport
        fields = ('reason',)
