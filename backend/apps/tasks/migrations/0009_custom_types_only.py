from django.db import migrations, models


def preserve_labels(apps, schema_editor):
    tasks = apps.get_model('tasks', 'Task').objects.using(schema_editor.connection.alias)
    tasks.filter(kind='regular').update(kind='Regular')
    tasks.filter(kind='ad_hoc').update(kind='Ad hoc')


class Migration(migrations.Migration):
    dependencies = [('tasks', '0008_task_assignments')]
    operations = [
        migrations.AlterField('task', 'kind', models.CharField(max_length=60, blank=True, default='')),
        migrations.RunPython(preserve_labels, migrations.RunPython.noop),
    ]
