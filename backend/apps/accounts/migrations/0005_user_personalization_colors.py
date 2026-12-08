from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('accounts', '0004_alter_user_avatar'),
    ]

    operations = [
        migrations.AddField(
            model_name='user',
            name='primary_color',
            field=models.CharField(
                choices=[('navy', 'Navy · #293766'), ('blue', 'Blue · #0b56c3')],
                default='navy',
                max_length=8,
            ),
        ),
        migrations.AddField(
            model_name='user',
            name='secondary_color',
            field=models.CharField(
                choices=[('navy', 'Navy · #293766'), ('blue', 'Blue · #0b56c3')],
                default='blue',
                max_length=8,
            ),
        ),
    ]
