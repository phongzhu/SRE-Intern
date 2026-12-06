from django.core.validators import FileExtensionValidator
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('accounts', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='user',
            name='avatar',
            field=models.ImageField(
                blank=True,
                upload_to='apps.accounts.models.user.avatar_upload_to',
                validators=[FileExtensionValidator(allowed_extensions=['jpg', 'jpeg', 'png', 'webp'])],
            ),
        ),
        migrations.AddField(
            model_name='user',
            name='body_font',
            field=models.CharField(
                choices=[('system', 'System default'), ('arial', 'Arial'), ('verdana', 'Verdana'), ('trebuchet', 'Trebuchet MS'), ('georgia', 'Georgia')],
                default='system',
                max_length=16,
            ),
        ),
        migrations.AddField(
            model_name='user',
            name='color_scheme',
            field=models.CharField(
                choices=[('coral', 'Coral'), ('ocean', 'Ocean'), ('forest', 'Forest'), ('violet', 'Violet'), ('sunset', 'Sunset')],
                default='coral',
                max_length=16,
            ),
        ),
        migrations.AddField(
            model_name='user',
            name='font_size',
            field=models.CharField(choices=[('small', 'Small'), ('medium', 'Medium'), ('large', 'Large')], default='medium', max_length=8),
        ),
        migrations.AddField(
            model_name='user',
            name='heading_font',
            field=models.CharField(
                choices=[('system', 'System default'), ('arial', 'Arial'), ('verdana', 'Verdana'), ('trebuchet', 'Trebuchet MS'), ('georgia', 'Georgia')],
                default='system',
                max_length=16,
            ),
        ),
    ]
