import apps.accounts.models.user
import django.core.validators
from django.db import migrations, models


def normalize_colors(apps, schema_editor):
    User = apps.get_model('accounts', 'User')
    mapping = {'navy': '#293766', 'blue': '#0b56c3'}
    for old, new in mapping.items():
        User.objects.filter(primary_color=old).update(primary_color=new)
        User.objects.filter(secondary_color=old).update(secondary_color=new)


def restore_color_names(apps, schema_editor):
    User = apps.get_model('accounts', 'User')
    mapping = {'#293766': 'navy', '#0b56c3': 'blue'}
    for old, new in mapping.items():
        User.objects.filter(primary_color=old).update(primary_color=new)
        User.objects.filter(secondary_color=old).update(secondary_color=new)


class Migration(migrations.Migration):
    dependencies = [
        ('accounts', '0005_user_personalization_colors'),
    ]

    operations = [
        migrations.RunPython(normalize_colors, restore_color_names),
        migrations.AlterField(
            model_name='user',
            name='primary_color',
            field=models.CharField(
                default='#293766',
                max_length=7,
                validators=[django.core.validators.RegexValidator(r'^#[0-9A-Fa-f]{6}$', 'Enter a six-digit hex color, such as #293766.')],
            ),
        ),
        migrations.AlterField(
            model_name='user',
            name='secondary_color',
            field=models.CharField(
                default='#0b56c3',
                max_length=7,
                validators=[django.core.validators.RegexValidator(r'^#[0-9A-Fa-f]{6}$', 'Enter a six-digit hex color, such as #293766.')],
            ),
        ),
        migrations.AddField(
            model_name='user',
            name='company_logo',
            field=models.ImageField(
                blank=True,
                upload_to=apps.accounts.models.user.company_logo_upload_to,
                validators=[django.core.validators.FileExtensionValidator(allowed_extensions=['jpg', 'jpeg', 'png', 'webp'])],
            ),
        ),
    ]
