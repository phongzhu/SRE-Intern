from django.db import migrations, models
from django.db.models.functions import Lower


class Migration(migrations.Migration):
    dependencies = [('tasks', '0005_task_times')]
    operations = [
        migrations.CreateModel(
            name='TaskType',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=60)),
            ],
            options={
                'ordering': ['name'],
                'constraints': [models.UniqueConstraint(Lower('name'), name='unique_task_type_name')],
            },
        ),
        migrations.AlterField('task', 'kind', models.CharField(default='regular', max_length=60)),
    ]
