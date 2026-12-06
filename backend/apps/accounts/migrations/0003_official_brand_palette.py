from django.db import migrations, models


def use_official_palette(apps, schema_editor):
    User = apps.get_model('accounts', 'User')
    User.objects.exclude(color_scheme='brand').update(color_scheme='brand')


class Migration(migrations.Migration):
    dependencies = [
        ('accounts', '0002_user_personalization'),
    ]

    operations = [
        migrations.RunPython(use_official_palette, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='user',
            name='color_scheme',
            field=models.CharField(
                choices=[('brand', 'Official brand palette')],
                default='brand',
                max_length=16,
            ),
        ),
    ]
