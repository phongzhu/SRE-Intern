import uuid

from django.db import migrations, models


def group_existing(apps, schema_editor):
    tasks = apps.get_model('tasks', 'Task').objects.using(schema_editor.connection.alias)
    for pk in tasks.values_list('pk', flat=True).iterator():
        tasks.filter(pk=pk).update(assignment_group=uuid.uuid4())


class Migration(migrations.Migration):
    dependencies = [('tasks', '0007_task_comments')]
    operations = [
        migrations.AddField('task', 'assignment_group', models.UUIDField(null=True)),
        migrations.RunPython(group_existing, migrations.RunPython.noop),
        migrations.AlterField('task', 'assignment_group', models.UUIDField(default=uuid.uuid4, editable=False)),
        migrations.AddField('task', 'assigned', models.BooleanField(default=True)),
        migrations.AddConstraint('task', models.UniqueConstraint(
            fields=('assignment_group', 'intern'), name='unique_intern_per_task_group')),
    ]
