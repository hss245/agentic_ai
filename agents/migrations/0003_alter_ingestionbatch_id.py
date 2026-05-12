from django.db import migrations, models

class Migration(migrations.Migration):

    dependencies = [
        ('agents', '0002_systemprompt_and_ingestionbatch'),
    ]

    operations = [
        migrations.AlterField(
            model_name='ingestionbatch',
            name='id',
            field=models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID'),
        ),
    ]