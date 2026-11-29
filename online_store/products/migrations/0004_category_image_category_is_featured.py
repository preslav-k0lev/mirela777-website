from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('products', '0003_sitesettings'),
    ]

    operations = [
        migrations.AddField(
            model_name='category',
            name='image',
            field=models.ImageField(blank=True, help_text='Category image', null=True, upload_to='categories/'),
        ),
        migrations.AddField(
            model_name='category',
            name='is_featured',
            field=models.BooleanField(default=False, help_text='Display as large featured card on homepage'),
        ),
    ]
