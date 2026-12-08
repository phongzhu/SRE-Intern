import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('accounts', '0006_custom_colors_and_company_logo'),
    ]

    operations = [
        migrations.AddField(
            model_name='user',
            name='background_color',
            field=models.CharField(
                default='#ffffff',
                max_length=7,
                validators=[django.core.validators.RegexValidator(
                    r'^#[0-9A-Fa-f]{6}$',
                    'Enter a six-digit hex color, such as #293766.',
                )],
            ),
        ),
        migrations.AddField(
            model_name='user',
            name='theme_mode',
            field=models.CharField(
                choices=[('light', 'Light'), ('dark', 'Dark')],
                default='light',
                max_length=8,
            ),
        ),
    ]
