from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('accounts', '0007_user_background_and_theme_mode'),
    ]

    operations = [
        migrations.AddField(
            model_name='user',
            name='website_name',
            field=models.CharField(default='Intern Portal', max_length=100),
        ),
        migrations.AddField(
            model_name='user',
            name='website_tagline',
            field=models.CharField(blank=True, default='eTap internship workspace', max_length=160),
        ),
    ]
