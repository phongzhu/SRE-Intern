from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('tasks', '0004_task_schedule_subtasks')]
    operations = [
        migrations.AddField('task', 'start_time', models.TimeField(null=True, blank=True)),
        migrations.AddField('task', 'end_time', models.TimeField(null=True, blank=True)),
    ]
