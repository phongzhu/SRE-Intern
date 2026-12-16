from django.db import migrations, models


def populate_start_dates(apps, schema_editor):
    tasks = apps.get_model('tasks', 'Task').objects.using(schema_editor.connection.alias)
    tasks.update(start_date=models.F('work_date'))


class Migration(migrations.Migration):
    dependencies = [('tasks', '0003_task_attachments')]
    operations = [
        migrations.AddField('task', 'start_date', models.DateField(null=True)),
        migrations.RunPython(populate_start_dates, migrations.RunPython.noop),
        migrations.AlterField('task', 'start_date', models.DateField()),
        migrations.AddField('task', 'subtasks', models.JSONField(default=list, blank=True)),
    ]
