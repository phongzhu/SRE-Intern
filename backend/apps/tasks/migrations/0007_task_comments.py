from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('tasks', '0006_task_types')]
    operations = [
        migrations.AddField('taskactivity', 'parent', models.ForeignKey(
            to='tasks.taskactivity', null=True, blank=True, related_name='replies', on_delete=models.SET_NULL,
        )),
        migrations.AlterField('taskactivity', 'kind', models.CharField(max_length=10, choices=[
            ('created', 'Created'), ('edited', 'Edited'), ('progress', 'Progress update'), ('feedback', 'Comment'),
        ])),
    ]
